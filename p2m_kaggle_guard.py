#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p2m_kaggle_guard.py — part_8 的 Kaggle 线看门狗（按账号并发能力动态分片）。

背景（2026-12-23 实测事故）：
  advance 在下一 grp 还没 bootstrap 完时就 dispatch kaggle-p8-fleet(start)，
  worker notebook 第 1 个 cell 从 raw.githubusercontent 拉 chunk_plan_<grp>_p8.json，
  此刻文件尚未入库 → HTTP 404 → 5 个内核全部 KernelWorkerStatus.ERROR，
  20 核静默空转 3 小时才被发现（GH 线单腿仍跑，所以不容易察觉）。

本脚本：
  1. 读 part8_state.json 取 active grp；
  2. 查 5 个 worker 的 kernel 状态；
  3. 若 plan 已入库、且 5 个 worker 全是 ERROR/CANCELLED（崩溃特征），
     则 dispatch kaggle-p8-fleet.yml(action=start) 重新拉起；
  4. 全是 COMPLETE 视为正常跑完，不重启（避免「拉起→立刻退出」空转循环）。

环境变量：
  GITHUB_TOKEN  dispatch 用（CI 里是 secrets.GITHUB_TOKEN）
  KAGGLE_TOKEN / KAGGLE_TOKEN_0 / KAGGLE_TOKEN_1  三账号 kaggle CLI 用（KAGGLE_API_TOKEN 环境变量）
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error

REPO = 'Barry-Wuu/goldbach-warzone-run'
GH = 'https://api.github.com'
WF = 'kaggle-p8-fleet.yml'
ACCOUNTS = ['wubarry', 'barrywuqq0', 'barrywuqq1']
TOK = {'wubarry': 'KAGGLE_TOKEN', 'barrywuqq0': 'KAGGLE_TOKEN_0', 'barrywuqq1': 'KAGGLE_TOKEN_1'}
CAPS_FILE = 'kaggle_fleet/account_caps.json'
TAG = os.environ.get('P2M_TAG', 'p8') or 'p8'
SLUG = '%s/' + TAG + '-%s-cert-worker-s%do%d'
ALIVE = ('RUNNING', 'INQUEUE', 'QUEUED', 'WAITING', 'PENDING')
DEAD = ('ERROR', 'CANCELLED', 'CANCELED')
WD = os.environ.get('P2M_WD') or os.getcwd()


def fleet_shards():
    """按 account_caps.json 展开 [(owner, global_shard, cap), ...]。"""
    caps = json.load(open(os.path.join(WD, CAPS_FILE), encoding='utf-8'))['accounts']
    out, s = [], 0
    for a in ACCOUNTS:
        for _ in range(int(caps.get(a, 0))):
            out.append((a, s, int(caps[a])))
            s += 1
    return out


def log(*a):
    print('[kaggle-guard %s] %s' % (time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a)), flush=True)


def gh(path, method='GET', payload=None):
    tok = os.environ.get('GITHUB_TOKEN', '').strip()
    h = {'Accept': 'application/vnd.github+json', 'User-Agent': 'p2m-kaggle-guard'}
    if tok:
        h['Authorization'] = 'Bearer ' + tok
    body = None
    if payload is not None:
        h['Content-Type'] = 'application/json'
        body = json.dumps(payload).encode()
    req = urllib.request.Request(GH + path, headers=h, data=body, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def active_grp():
    try:
        st = json.load(open(os.path.join(WD, 'part%s_state.json' % TAG[1:]), encoding='utf-8'))
    except Exception as e:
        log('读 part8_state.json 失败 %r' % (e,))
        return None
    grp = (st.get('active') or '').strip()
    done = st.get('done') or []
    if not grp:
        return None
    if grp in done:
        log('%s 已在 done 列表里，视为收官' % grp)
        return None
    return grp


def plan_ready(grp):
    """plan 必须已入库：worker 第 1 个 cell 拉不到就 404 崩（历史事故点）。"""
    local = os.path.join(WD, 'chunk_plan_%s_%s.json' % (grp, TAG))
    if not os.path.exists(local):
        return False
    url = 'https://raw.githubusercontent.com/%s/main/chunk_plan_%s_%s.json' % (REPO, grp, TAG)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'p2m-kaggle-guard'})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status == 200 and len(r.read()) > 1000
    except Exception as e:
        log('plan 探测失败 %r' % (e,))
        return False


def kernel_status(slug, token=''):
    try:
        env = os.environ.copy()
        if token:
            env['KAGGLE_API_TOKEN'] = token
        r = subprocess.run([sys.executable, '-m', 'kaggle', 'kernels', 'status', slug],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, timeout=90)
        m = re.search(r'KernelWorkerStatus\.(\w+)', r.stdout.decode('utf-8', 'replace'))
        return m.group(1) if m else 'UNKNOWN'
    except Exception as e:
        return 'ERR:' + repr(e)[:40]


def fleet_run_active():
    try:
        rs = gh('/repos/%s/actions/workflows/%s/runs?per_page=8' % (REPO, WF)).get('workflow_runs', [])
    except Exception as e:
        log('查 fleet run 失败 %r' % (e,))
        return False
    for r in rs:
        if r.get('status') in ('queued', 'in_progress', 'waiting', 'pending'):
            log('fleet workflow 有 active run（%s %s），不重复 dispatch' % (r.get('id'), r.get('status')))
            return True
    return False


def dispatch_start(grp):
    try:
        gh('/repos/%s/actions/workflows/%s/dispatches' % (REPO, WF),
           method='POST', payload={'ref': 'main', 'inputs': {'grp': grp, 'action': 'start', 'tag': TAG}})
        log('已 dispatch %s (grp=%s action=start)' % (WF, grp))
        return True
    except urllib.error.HTTPError as e:
        log('dispatch HTTP %s' % e.code)
        return False
    except Exception as e:
        log('dispatch 失败 %r' % (e,))
        return False


def main():
    grp = active_grp()
    if not grp:
        log('没有 active grp，退出')
        return 0
    if not plan_ready(grp):
        log('%s 的 chunk_plan 还没入库（bootstrap 未完成），不拉起（等下一轮）' % grp)
        return 0
    shards = fleet_shards()
    sts = []
    for owner, i, cap in shards:
        tok = os.environ.get(TOK[owner], '').strip()
        sts.append(kernel_status(SLUG % (owner, grp, i, cap), tok))
    log('%s fleet(%d): %s' % (grp, len(shards), sts))
    if any(s in ALIVE for s in sts):
        log('fleet 活着，不动')
        return 0
    if not any(s in DEAD for s in sts):
        log('fleet 既非活也非崩（可能已 COMPLETE 正常收官），不重启')
        return 0
    if fleet_run_active():
        return 0
    log('%s fleet 全灭 → 重新拉起 %d 分片（%d 核）' % (grp, len(shards), len(shards) * 4))
    dispatch_start(grp)
    return 0


if __name__ == '__main__':
    sys.exit(main())
