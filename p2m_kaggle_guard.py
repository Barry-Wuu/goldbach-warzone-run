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
# 战区由 part_queue.json 决定（见 current_zone()）。
# 2026-12-24 修：原来 TAG 写死 'p8'、读 part8_state.json —— 战区推进到
# part_9 / part_10 之后，guard 一直在查一个早就收官的大区，等于没看
# （而它的 cron 在本仓库又从不触发）。现在跟着队列走。
TAG = os.environ.get('P2M_TAG', '') or ''
PART = ''
STATE_FILE = ''
COOLDOWN = 900   # 秒：两次「重新拉起」之间的最小间隔（避免 Kaggle 限流下反复推）
TOPUP_COOLDOWN = 4 * 3600   # 秒：缺分片的补齐窗口（同一 grp 4 小时内只补一次）
SLUG = '%s/' + TAG + '-%s-cert-worker-s%do%d'
ALIVE = ('RUNNING', 'INQUEUE', 'QUEUED', 'WAITING', 'PENDING')
DEAD = ('ERROR', 'CANCELLED', 'CANCELED')
# 已正常跑完（内核存在，分片任务做完了）—— 与「内核根本不存在」要分开：
# 2026-12-25 实测，wubarry 的 4 个分片 push 时被 429，从没推起来；
# guard 看到 UNKNOWN 当成「已收官」，于是永远不补 —— 28 核只用了 12 核。
DONE = ('COMPLETE',)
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


def current_zone():
    """当前在推的大区：(part, tag, state_file)。

    按 part_queue.json 取**第一个未 done** 的 part（done = 已收官），
    tag 用队列里的，避免手写死。
    """
    global TAG, PART, STATE_FILE
    try:
        q = json.load(open(os.path.join(WD, 'part_queue.json'), encoding='utf-8'))
    except Exception as e:
        log('读 part_queue.json 失败 %r' % (repr(e)[:80],))
        return None
    done = set(q.get('done') or [])
    for ent in (q.get('order') or []):
        if ent.get('part') in done:
            continue
        part = ent.get('part') or ''
        num = re.sub(r'\D', '', part)
        tag = ent.get('tag') or ('p%s' % num)
        TAG, PART, STATE_FILE = tag, part, 'part%s_state.json' % num
        log('当前大区: %s (tag=%s, state=%s)' % (part, tag, STATE_FILE))
        return (part, tag, STATE_FILE)
    log('队列里没有待办大区')
    return None


def active_grp():
    sf = STATE_FILE or ('part%s_state.json' % TAG[1:])
    try:
        st = json.load(open(os.path.join(WD, sf), encoding='utf-8'))
    except Exception as e:
        log('读 %s 失败 %r' % (sf, repr(e)[:80]))
        return None
    done = set(st.get('done') or [])
    grp = (st.get('active') or '').strip()
    if grp and grp not in done:
        return grp
    # active 可能已经收官（advance 先把当前 grp 记 done，再指向下一个）：
    # 往后找第一个还没收官的 grp —— 那才是要拉 worker 的那个。
    for i in range(1, 26):
        g = 'grp%02d' % i
        if g not in done:
            log('active=%s 已收官，改盯 %s' % (grp or '-', g))
            return g
    log('%s 的 25 个 grp 全部收官' % PART)
    return None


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


def dispatch_cooldown_ok():
    """冷却：两次拉起之间至少 COOLDOWN 秒。

    Kaggle 限流（429 / batch CPU 会话上限）时，每轮 sweep 都推一次只会让限流
    更严重 —— 拉起来一次，等够时间再试。
    """
    p = os.path.join(WD, 'state', 'guard_dispatch.json')
    try:
        last = float((json.load(open(p)) or {}).get('at') or 0)
    except Exception:
        last = 0
    if time.time() - last < COOLDOWN:
        log('距上次拉起不足 %d 秒，本轮不再 dispatch（等限流恢复）' % COOLDOWN)
        return False
    return True


def grp_work_left(grp):
    """该 grp 是否还有没证完的活（link 未全证 / 节点未 Proved）。

    用来判断「fleet 要不要补分片」：link 全证完 = 这个 grp 的活干完了，
    再推 worker 也是空跑。查分解树（9 次 GET），不用检索口径。
    """
    num = re.sub(r'\D', '', PART or '')
    pf = os.path.join(WD, 'part%s_grp_parents.json' % num)
    try:
        reg = json.load(open(pf, encoding='utf-8'))
    except Exception as e:
        log('读 %s 失败 %r' % (os.path.basename(pf), repr(e)[:50]))
        return True
    tid = (reg.get(grp) or {}).get('tid')
    if not tid:
        return True
    try:
        t = g('/theorems/' + tid)
    except Exception:
        return True
    if (t or {}).get('status') == 'Proved':
        return False
    try:
        dec = (g('/theorems/%s/decompositions' % tid) or {}).get('decompositions') or []
    except Exception:
        return True
    best = []
    for e in dec:
        if e.get('deprecated_at'):
            continue
        kk = [c for c in (e.get('children') or []) if c.get('theorem_name')]
        if len(kk) > len(best):
            best = kk
    links = [c for c in best if re.search(r'_s\d+[a-z]?$', c.get('theorem_name') or '')]
    if not links:
        return True
    return any(c.get('status') != 'Proved' for c in links)


def topup_due(grp):
    """缺分片的补齐窗口：同一 grp 最多 4 小时补一次（防反复 push 把 Kaggle API 打出 429）。

    死核（ERROR/CANCELLED）不走这个窗口 —— 那是崩溃，要尽快拉起。
    """
    path = os.path.join(WD, 'state', 'fleet_topup_%s_%s.json' % (TAG, grp))
    try:
        last = float((json.load(open(path)) or {}).get('at') or 0)
    except Exception:
        last = 0
    if time.time() - last < TOPUP_COOLDOWN:
        log('距上次补齐不足 %d 秒，本轮不补' % TOPUP_COOLDOWN)
        return False
    try:
        os.makedirs(os.path.join(WD, 'state'), exist_ok=True)
        json.dump({'at': time.time(), 'grp': grp}, open(path, 'w'))
    except Exception as e:
        log('写补齐标记失败 %r' % (repr(e)[:60],))
    return True


def main():
    if not current_zone():
        log('没有待办大区，退出')
        return 0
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
    alive = [s for s in sts if s in ALIVE]
    dead = [s for s in sts if s in DEAD]
    done = [s for s in sts if s in DONE]
    missing = [s for s in sts if s not in ALIVE and s not in DEAD and s not in DONE]
    if len(alive) == len(sts):
        log('fleet 满编（%d/%d 分片在跑），不动' % (len(alive), len(sts)))
        return 0
    # 战区还有活吗？link 全证完 = 这个 grp 干完了，补分片也是空跑。
    if not grp_work_left(grp):
        log('%s 的 link 已全证完，fleet 不用补' % grp)
        return 0
    if not dead and not missing:
        log('fleet 全部 COMPLETE（%d 分片跑完），等 GH 线收尾' % len(done))
        return 0
    if dead:
        log('fleet 有 %d 个死核（%s）→ 拉起' % (len(dead), ','.join(dead)))
    else:
        log('fleet 缺 %d 个分片（没推起来 / 探不到：%s）→ 补齐' % (len(missing), ','.join(missing[:4])))
        if not topup_due(grp):
            return 0
    if fleet_run_active():
        return 0
    if not dispatch_cooldown_ok():
        return 0
    log('%s fleet 补齐 → 拉起 %d 分片（%d 核）' % (grp, len(shards), len(shards) * 4))
    dispatch_start(grp)
    try:
        os.makedirs(os.path.join(WD, 'state'), exist_ok=True)
        json.dump({'at': time.time(), 'grp': grp},
                  open(os.path.join(WD, 'state', 'guard_dispatch.json'), 'w'))
    except Exception as e:
        log('写冷却标记失败 %r' % (repr(e)[:60],))
    return 0


if __name__ == '__main__':
    sys.exit(main())
