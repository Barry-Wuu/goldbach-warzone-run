#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""part_8（57000000-57999999，25 个 grp）流水线推进器。

在 sweep-grpNN-p8.yml 的 rechain job 末尾调用（幂等，随时可跑）：

  1) 只有当当前 grp 的父节点 status == Proved 才动作（点亮判据，用户 2026-12-18 规则）；
  2) 下一个 grp = grp(N+1)。若当前已是 grp25 → 记 part8_state.json 全部完成；
  3) 下一个 grp 若已 bootstrap 过（all_<grp>_ids_p8.json 满 2000 条）→ 直接 dispatch 它的 sweep；
     否则生成 sweep-grpNN-p8.yml（从 grp01 模板替换参数）+ part8_state.json，commit/push，
     再 dispatch bootstrap-part8.yml（通用 bootstrap，输入 grp）。

用法：
  P2M_GRP=grp01 P2M_PART=part_8 P2M_PARENT_TID=... GITHUB_TOKEN=... P2M_API_KEY=... \
      python3 p2m_part8_advance.py [--dry-run] [--force]
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, urllib.error

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'
TPL_GRP = 'grp01'
TPL_WF = '.github/workflows/sweep-grp01-p8.yml'
TPL_UUID = 'bff19d8a-0cf0-5652-a883-7ce5d97812a0'


def log(*a):
    print('[part8-advance %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def gh_dispatch(wf, inputs):
    tok = os.environ.get('GITHUB_TOKEN', '').strip()
    if not tok:
        log('no GITHUB_TOKEN, skip dispatch', wf)
        return False
    body = json.dumps({'ref': 'main', 'inputs': inputs or {}}).encode()
    req = urllib.request.Request(
        '%s/repos/%s/actions/workflows/%s/dispatches' % (GH, REPO, wf),
        data=body, method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok,
                 'Accept': 'application/vnd.github+json'})
    for attempt in range(6):
        try:
            r = urllib.request.urlopen(req, timeout=60)
            log('dispatch %s -> HTTP %s' % (wf, r.status))
            return True
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:200]
            log('dispatch FAIL %s: %s %s' % (wf, e.code, body))
            # 404/422：刚 push 的新 workflow 文件索引可能延迟几秒；502：GitHub 瞬时错误
            if e.code in (404, 422, 502):
                time.sleep(8)
                continue
            return False
        except Exception as e:
            log('dispatch EXC: %r' % (e,))
            time.sleep(10)
    return False


def wf_has_active_run(wf):
    """该 workflow 当前是否有排队/进行中的 run（防重复 dispatch）。"""
    tok = os.environ.get('GITHUB_TOKEN', '').strip()
    if not tok:
        return False
    try:
        req = urllib.request.Request(
            '%s/repos/%s/actions/workflows/%s/runs?per_page=10' % (GH, REPO, wf),
            headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok,
                     'Accept': 'application/vnd.github+json'})
        r = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
        busy = {'in_progress', 'queued', 'pending', 'requested', 'waiting', 'action_required'}
        self_id = os.environ.get('GITHUB_RUN_ID', '').strip()
        for it in r.get('workflow_runs', []):
            if self_id and str(it.get('id')) == self_id:
                continue
            if it.get('status') in busy:
                return True
    except Exception as e:
        log('wf_has_active_run(%s) check failed: %r' % (wf, e))
    return False


def commit_push(paths, msg, dry=False):
    """git add 指定文件 → commit → pull --rebase → push（带重试）。"""
    if dry:
        log('[dry] would commit/push: %s' % paths)
        return True
    add = [p for p in paths if os.path.exists(os.path.join(WD, p))]
    r = run(['git', '-C', WD, 'add', '--'] + add)
    if r.returncode != 0:
        log('git add failed:', r.stderr[:200])
    if run(['git', '-C', WD, 'diff', '--cached', '--quiet']).returncode == 0:
        log('no staged diff, skip commit')
        return True
    r = run(['git', '-C', WD, '-c', 'user.name=prove2me-bot',
             '-c', 'user.email=bot@prove2me.local', 'commit', '-m', msg])
    if r.returncode != 0:
        log('commit failed:', (r.stderr or r.stdout)[:200])
    for i in range(12):
        run(['git', '-C', WD, 'pull', '--rebase', '--autostash'])
        r = run(['git', '-C', WD, 'push', 'origin', 'main'])
        if r.returncode == 0:
            log('pushed:', msg)
            return True
        log('push attempt %d failed: %s' % (i + 1, (r.stderr or r.stdout)[:160]))
        # 并发写 main 时固定 15s 退避正好踩在同一节拍上；改成抖动退避 + 多次重试
        time.sleep(2 + (i * 5) % 9)
    return False


def gen_sweep_workflow(nxt, base, tid):
    """从 grp01 模板生成 sweep-grpNN-p8.yml 文本（无 schedule，rechain 已带 advance）。"""
    t = open(os.path.join(WD, TPL_WF), encoding='utf-8').read()
    # 去掉 schedule 块（新 grp 靠 bootstrap/advance/rechain 驱动，不靠 cron）
    t = re.sub(r"  schedule:\n    - cron: '[^']*'\n", '', t)
    t = t.replace(TPL_GRP, nxt)
    t = t.replace('57000000', str(base))
    t = t.replace(TPL_UUID, tid)
    # prep wrapper 只有 grp01 有；后续 grp 直接用 env 参数化的 p2m_grp05_prep
    t = t.replace('P2M_PREP=p2m_%s_p8_prep' % nxt, 'P2M_PREP=p2m_grp05_prep')
    return t


def load_parents():
    p = os.path.join(WD, 'part8_grp_parents.json')
    return json.load(open(p, encoding='utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true',
                    help='忽略父节点 Proved 检查（测试/补推）')
    a = ap.parse_args()

    grp = os.environ.get('P2M_GRP', '').strip()
    part = os.environ.get('P2M_PART', '').strip()
    ptid = os.environ.get('P2M_PARENT_TID', '').strip()
    if not grp.startswith('grp'):
        log('P2M_GRP 未设，跳过')
        return 0
    if part and part != 'part_8':
        log('非 part_8（%s），跳过' % part)
        return 0

    if not a.force:
        if not ptid:
            log('无 P2M_PARENT_TID，跳过')
            return 0
        try:
            st = g('/theorems/%s' % ptid).get('status')
        except Exception as e:
            log('父节点查询失败 %r' % (e,))
            return 0
        if st != 'Proved':
            log('%s 父节点 status=%s（未收官），不推进' % (grp, st))
            # 自愈看门狗：rechain 刚 dispatch 过下一轮就应看到 active run；
            # 若没有（dispatch 失败/网络抖动），这里补一次，避免链条断掉。
            wf_self = os.environ.get('P2M_WORKFLOW', '').strip() or ('sweep-%s-p8.yml' % grp)
            if not a.force and not wf_has_active_run(wf_self):
                ok_wd = gh_dispatch(wf_self, {'max_chunks': '96'})
                log('watchdog: 无 active run，补 dispatch %s ok=%s' % (wf_self, ok_wd))
            return 0

    n = int(grp[3:])
    parents = load_parents()
    sp = os.path.join(WD, 'part8_state.json')
    try:
        state = json.load(open(sp, encoding='utf-8'))
    except Exception:
        state = {'part8_base': 57000000,
                 'grps': ['grp%02d' % i for i in range(1, 26)],
                 'active': grp, 'done': []}
    done = sorted(set(state.get('done', [])) | {grp})

    if n >= 25:
        state.update({'done': done, 'active': None,
                      'updated': time.strftime('%Y-%m-%d %H:%M:%S')})
        if not a.dry_run:
            json.dump(state, open(sp, 'w'), ensure_ascii=False, indent=1)
        log('=== part_8 grp01..grp25 全部 Proved，流水线完成 ===')
        commit_push(['part8_state.json'], 'chore(part8): all 25 grps proved', a.dry_run)
        return 0

    nxt = 'grp%02d' % (n + 1)
    base = 57000000 + n * 40000
    tid = parents[nxt]['tid']
    log('点亮 %s -> 推进到 %s (base=%d tid=%s)' % (grp, nxt, base, tid))

    old_done = sorted(set(state.get('done', [])))
    old_active = state.get('active')
    state_changed = (old_done != done or old_active != nxt)
    state.update({'done': done, 'active': nxt})
    to_push = []
    wf_rel = '.github/workflows/sweep-%s-p8.yml' % nxt
    wf_abs = os.path.join(WD, wf_rel)
    if state_changed:
        state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
        if not a.dry_run:
            json.dump(state, open(sp, 'w'), ensure_ascii=False, indent=1)
        to_push.append('part8_state.json')
    if not os.path.exists(wf_abs):
        t = gen_sweep_workflow(nxt, base, tid)
        if a.dry_run:
            log('[dry] generated %s (%d bytes)' % (wf_rel, len(t)))
            log(t[:1200])
        else:
            open(wf_abs, 'w', encoding='utf-8').write(t)
        to_push.append(wf_rel)

    # 是否已经 bootstrap 过（registry 里满 2000 条 chunk id）
    bootstrapped = False
    ids_p = os.path.join(WD, 'all_%s_ids_p8.json' % nxt)
    if os.path.exists(ids_p):
        try:
            bootstrapped = len(json.load(open(ids_p))) >= 2000
        except Exception:
            bootstrapped = False

    if not commit_push(to_push, 'chore(part8): advance %s -> %s' % (grp, nxt), a.dry_run):
        log('commit_push 失败，放弃 dispatch（下轮会重试）')
        # 父节点已 Proved 后 sweep 链会自然停止（rechain 判定收官不续跑），
        # 没人会来重试 advance —— 补 dispatch 自己的 sweep 让 advance 再跑一轮。
        wf_self = os.environ.get('P2M_WORKFLOW', '').strip() or ('sweep-%s-p8.yml' % grp)
        try:
            ok_retry = gh_dispatch(wf_self, {'max_chunks': '96'})
            log('commit_push 失败 → 补 dispatch %s 下轮重试，ok=%s' % (wf_self, ok_retry))
        except Exception as e:
            log('补 dispatch 失败 %r' % (e,))
        return 1

    if a.dry_run:
        log('[dry] dispatch=%s' % ('sweep' if bootstrapped else 'bootstrap'))
        return 0

    time.sleep(5)
    if bootstrapped:
        wf_t = 'sweep-%s-p8.yml' % nxt
        if not a.force and wf_has_active_run(wf_t):
            log('%s 已有 active run，跳过重复 dispatch' % wf_t)
            ok = True
        else:
            ok = gh_dispatch(wf_t, {})
            log('%s 已 bootstrap -> dispatch sweep，ok=%s' % (nxt, ok))
    else:
        if not a.force and wf_has_active_run('bootstrap-part8.yml'):
            log('bootstrap-part8.yml 已有 active run，跳过重复 dispatch')
            ok = True
        else:
            ok = gh_dispatch('bootstrap-part8.yml', {'grp': nxt})
            log('%s 未 bootstrap -> dispatch bootstrap-part8，ok=%s' % (nxt, ok))

    # 已收官的 grp 必须先释放它的 Kaggle worker：否则 5 个 batch CPU 会话名额被占满，
    # 下一个 grp 的 push 会被 429 "Maximum batch CPU session count of 5 reached" 拒掉。
    # （2026-12-23 实测：grp01 的 5 个 worker 收官后仍 RUNNING 11 小时，grp02/grp03 推不上去）
    if not a.dry_run:
        for _ in range(40):
            if not wf_has_active_run('kaggle-p8-fleet.yml'):
                break
            time.sleep(15)
        ok_s = gh_dispatch('kaggle-p8-fleet.yml', {'grp': grp, 'action': 'stop'})
        log('%s dispatch kaggle-p8-fleet stop（释放 60 核名额），ok=%s' % (grp, ok_s))
        for _ in range(40):
            time.sleep(15)
            if not wf_has_active_run('kaggle-p8-fleet.yml'):
                break

    # Kaggle 60 核线（3 账号 × 5 会话 × 4 核）：与 GH 线合为 80 核；每个 grp 只拉起一次。
    # 关键：必须等下一 grp 的 chunk_plan_<grp>_p8.json 入库后才能推 worker——
    # 否则 worker 在第 1 个 cell 拉 plan 拿到 404，15 个内核全部 ERROR，60 核空转
    # （2026-12-23 grp04 实测空转 3 小时才被发现）。
    # 未 bootstrap 就交给 kaggle-p8-guard（每 10 分钟自愈），bootstrap 完成后自动拉起。
    marker = 'p8_kaggle_%s.json' % nxt
    plan_p = os.path.join(WD, 'chunk_plan_%s_p8.json' % nxt)
    if not (bootstrapped and os.path.exists(plan_p)):
        log('%s 尚未 bootstrap（%s 未入库）→ 不推 Kaggle fleet，交给 kaggle-p8-guard 自愈'
            % (nxt, os.path.basename(plan_p)))
    elif not os.path.exists(os.path.join(WD, marker)):
        if not a.force and wf_has_active_run('kaggle-p8-fleet.yml'):
            log('kaggle-p8-fleet.yml 已有 active run，跳过重复 dispatch')
        else:
            ok_k = gh_dispatch('kaggle-p8-fleet.yml', {'grp': nxt, 'action': 'start'})
            log('%s dispatch kaggle-p8-fleet，ok=%s' % (nxt, ok_k))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
