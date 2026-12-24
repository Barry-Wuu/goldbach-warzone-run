#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用 part_N 流水线推进器：支持 part_6/7/9/10 自动接力。"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, urllib.error

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'
QUEUE_FILE = 'part_queue.json'


def log(*a):
    print('[part-advance %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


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
            if e.code in (404, 422, 502):
                time.sleep(8)
                continue
            return False
        except Exception as e:
            log('dispatch EXC: %r' % (e,))
            time.sleep(10)
    return False


def wf_has_active_run(wf):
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
    if dry:
        log('[dry] would commit/push: %s' % paths)
        return True
    add = [p for p in paths if os.path.exists(os.path.join(WD, p))]
    if add:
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
        time.sleep(2 + (i * 5) % 9)
    return False


WF_DIR = os.path.join('.github', 'workflows')


def part_workflow_files(part, tag=None):
    """这个大区专用的 workflow 文件（sweep-grpNN-<tag>.yml + bootstrap-part<N>.yml）。

    判据是 part_queue.json 里该 part 的 tag（p6 / p7 / p9 / p10 …），
    不用按文件名猜 —— 不同 part 的 grp 编号会重名（grp25-p6 与 grp25-p7
    都是同一个 grp 号），只按 grp 号删会误伤另一个大区。
    """
    tag = tag or tag_of(part)
    pnum = part_num(part)
    out = []
    d = os.path.join(WD, WF_DIR)
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.yml'):
            continue
        if re.match(r'^sweep-grp\d+-%s\.yml$' % re.escape(tag), fn):
            out.append(fn)
        elif fn == 'bootstrap-part%d.yml' % pnum:
            out.append(fn)
    return out


def cleanup_done_workflows(parts, tags=None, dry=False):
    """已收官大区的 workflow 自动清掉。

    为什么清：收官后再留着一堆 sweep-grpXX-p6.yml，只会躺在 Actions 列表里，
    还可能被人误 dispatch（那个大区已经不需要再派工了）。
    判据 = part_queue.json 的 done —— 队列记 done 的那一刻就删。

    还有 active/queued run 的文件先留一轮：那轮跑完时它的 advance 步骤会再清一次
    （wf_has_active_run 会排除自己这个 run），所以不会漏，也不会砍掉在跑的 run。
    """
    tags = tags or {}
    removed = []
    for part in parts or ():
        for fn in part_workflow_files(part, tags.get(part)):
            ap = os.path.join(WD, WF_DIR, fn)
            if not os.path.exists(ap):
                continue
            if wf_has_active_run(fn):
                log('%s：%s 还有 active run，本轮先不清（下一轮补清）' % (part, fn))
                continue
            if dry:
                log('[dry] 会清掉 %s' % fn)
                removed.append(fn)
                continue
            r = run(['git', '-C', WD, 'rm', '-q', '--', os.path.join(WF_DIR, fn)])
            if r.returncode != 0:
                log('git rm %s 失败: %s' % (fn, (r.stderr or '')[:120]))
                continue
            log('已收官大区 %s：清掉 workflow %s' % (part, fn))
            removed.append(fn)
    return removed


def part_num(part):
    m = re.match(r'^part_(\d+)$', part or '')
    return int(m.group(1)) if m else 0


def tag_of(part):
    return 'p%d' % part_num(part)


def load_queue():
    try:
        return json.load(open(os.path.join(WD, QUEUE_FILE), encoding='utf-8'))
    except Exception:
        return {'order': [], 'done': []}


def theorem_status(tid):
    try:
        return g('/theorems/%s' % tid).get('status')
    except Exception as e:
        log('status fail %s: %r' % (tid, e))
        return None


def grp_statuses(pnum):
    """查该 part 25 个 grp 父节点状态 -> {grp: status}。"""
    pfile = os.path.join(WD, 'part%d_grp_parents.json' % pnum)
    parents = json.load(open(pfile, encoding='utf-8'))
    out = {}
    for i in range(1, 26):
        grp = 'grp%02d' % i
        rec = parents.get(grp) or {}
        out[grp] = theorem_status(rec.get('tid', '')) or 'Unknown'
    return out


def start_next_part(cur_state_path, cur_state, cur_part, dry=False):
    """当前 part 已全部 Proved：从 part_queue.json 找下一个未 Proved 的 part 并启动。"""
    q = load_queue()
    done_parts = set(q.get('done') or [])
    if cur_part:
        done_parts.add(cur_part)
    order = q.get('order') or []
    chosen = None
    for ent in order:
        p = ent.get('part')
        if p in done_parts:
            continue
        st = theorem_status(ent.get('tid', ''))
        if st == 'Proved':
            log('queue: %s 已 Proved（外部已证），记 done 跳过' % p)
            done_parts.add(p)
            continue
        chosen = ent
        break
    q['done'] = sorted(done_parts)
    # 已收官大区的 workflow 立刻清掉（含本轮刚收官的那个）。
    # 清理走 git rm —— 删除会进暂存区，跟着下面这次 commit 一起提交。
    _tags = {e.get('part'): e.get('tag') for e in (order or [])}
    cleanup_done_workflows(q['done'], _tags, dry)
    if not chosen:
        log('queue 已无待办 part —— 全部任务完成')
        cur_state_path and json.dump(cur_state, open(os.path.join(WD, cur_state_path), 'w'),
                                     ensure_ascii=False, indent=1)
        json.dump(q, open(os.path.join(WD, QUEUE_FILE), 'w'), ensure_ascii=False, indent=1)
        commit_push([cur_state_path, QUEUE_FILE], 'chore(part): queue exhausted', dry)
        return 0
    pnum = int(chosen.get('num') or part_num(chosen.get('part')))
    ptag = chosen.get('tag') or ('p%d' % pnum)
    ppart = chosen.get('part')
    sts = grp_statuses(pnum)
    done = [g for g, s in sts.items() if s == 'Proved']
    opens = [g for g, s in sts.items() if s != 'Proved']
    nxt = opens[0] if opens else None
    log('queue: 切换到 %s (tag=%s) -> active=%s done=%d/25' % (ppart, ptag, nxt, len(done)))
    nsp = 'part%d_state.json' % pnum
    nstate = {'grps': ['grp%02d' % i for i in range(1, 26)],
              'active': nxt, 'done': done,
              'updated': time.strftime('%Y-%m-%d %H:%M:%S')}
    files = [QUEUE_FILE]
    if cur_state_path:
        files.append(cur_state_path)
    if nxt:
        files.append(nsp)
    if not dry:
        json.dump(q, open(os.path.join(WD, QUEUE_FILE), 'w'), ensure_ascii=False, indent=1)
        json.dump(cur_state, open(os.path.join(WD, cur_state_path), 'w'),
                  ensure_ascii=False, indent=1) if cur_state_path else None
        if nxt:
            json.dump(nstate, open(os.path.join(WD, nsp), 'w'), ensure_ascii=False, indent=1)
    if not commit_push(files, 'chore(part): switch to %s (active=%s)' % (ppart, nxt), dry):
        log('切换 commit_push 失败，下轮重试')
        return 1
    if not nxt:
        log('%s 的 25 个 grp 已全 Proved，继续下一 part' % ppart)
        q['done'] = sorted(set(q['done']) | {ppart})
        if not dry:
            json.dump(q, open(os.path.join(WD, QUEUE_FILE), 'w'), ensure_ascii=False, indent=1)
        return start_next_part(None, {}, ppart, dry)
    if dry:
        return 0
    ids_p = os.path.join(WD, 'all_%s_ids_%s.json' % (nxt, ptag))
    boot = False
    if os.path.exists(ids_p):
        try:
            boot = len(json.load(open(ids_p))) >= 2000
        except Exception:
            boot = False
    wf_t = 'sweep-%s-%s.yml' % (nxt, ptag)
    if boot:
        ok = gh_dispatch(wf_t, {})
        log('%s 已 bootstrap -> dispatch %s，ok=%s' % (ppart, wf_t, ok))
    else:
        ok = gh_dispatch('bootstrap-part%d.yml' % pnum, {'grp': nxt})
        log('%s 未 bootstrap -> dispatch bootstrap-part%d (%s)，ok=%s'
            % (ppart, pnum, nxt, ok))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()

    grp = os.environ.get('P2M_GRP', '').strip()
    part = os.environ.get('P2M_PART', '').strip()
    ptid = os.environ.get('P2M_PARENT_TID', '').strip()
    if not grp.startswith('grp'):
        log('P2M_GRP 未设，跳过')
        return 0
    pnum = part_num(part)
    if pnum <= 0:
        log('P2M_PART 非 part_N 格式（%s），跳过' % part)
        return 0
    tag = tag_of(part)
    state_name = 'part%d_state.json' % pnum
    sp = os.path.join(WD, state_name)

    # 每次 advance 都顺手清一遍「已收官大区遗留的 workflow」：
    # 收官那一轮可能因为还有 active run 没删掉，这一轮补上。
    _q = load_queue()
    if _q.get('done'):
        _rm = cleanup_done_workflows(_q.get('done'),
                                     {e.get('part'): e.get('tag') for e in (_q.get('order') or [])},
                                     a.dry_run)
        if _rm:
            # 删除已在暂存区（git rm），这里单独提交一次 —— 后面某些早退分支
            # 不会再有 commit_push，暂存的删除会跟着 runner 一起消失。
            commit_push([], 'chore(workflows): 清理已收官大区的 workflow', a.dry_run)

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
            wf_self = os.environ.get('P2M_WORKFLOW', '').strip() or ('sweep-%s-%s.yml' % (grp, tag))
            if not wf_has_active_run(wf_self):
                ok_wd = gh_dispatch(wf_self, {'max_chunks': '96'})
                log('watchdog: 无 active run，补 dispatch %s ok=%s' % (wf_self, ok_wd))
            return 0

    n = int(grp[3:])
    parents = json.load(open(os.path.join(WD, 'part%d_grp_parents.json' % pnum), encoding='utf-8'))
    try:
        state = json.load(open(sp, encoding='utf-8'))
    except Exception:
        state = {'grps': ['grp%02d' % i for i in range(1, 26)],
                 'active': grp, 'done': []}
    done = sorted(set(state.get('done', [])) | {grp})

    if n >= 25:
        state.update({'done': done, 'active': None,
                      'updated': time.strftime('%Y-%m-%d %H:%M:%S')})
        log('=== %s grp01..grp25 全部 Proved，切换下一 part ===' % part)
        if not a.dry_run:
            for _ in range(40):
                if not wf_has_active_run('kaggle-p8-fleet.yml'):
                    break
                time.sleep(15)
            ok_s = gh_dispatch('kaggle-p8-fleet.yml', {'grp': grp, 'action': 'stop', 'tag': tag})
            log('%s dispatch kaggle fleet stop，ok=%s' % (grp, ok_s))
            for _ in range(40):
                time.sleep(15)
                if not wf_has_active_run('kaggle-p8-fleet.yml'):
                    break
        return start_next_part(state_name, state, part, a.dry_run)

    # 下一个**真正要干**的 grp：父节点已被证完的（对方先证完的大区）直接跳过 ——
    # 不给它建点、不给它推 worker。
    # 2026-12-24 实测：part_10 的 grp11/grp12 早就被对方证完，advance 却照样
    # 一路推 7 个 Kaggle kernel，十几分钟内把账号推到 429 限流，舰队整个哑掉。
    nxt = None
    for _i in range(n + 1, 26):
        cand = 'grp%02d' % _i
        stt = theorem_status((parents.get(cand) or {}).get('tid', ''))
        if stt == 'Proved':
            log('%s 父节点已 Proved —— 跳过（不建点、不推 worker）' % cand)
            done = sorted(set(done) | {cand})
            continue
        nxt = cand
        break
    if not nxt:
        log('%s 剩下的 grp 全部已 Proved，整个 part 收官' % part)
        state.update({'done': done, 'active': None,
                      'updated': time.strftime('%Y-%m-%d %H:%M:%S')})
        if not a.dry_run:
            json.dump(state, open(sp, 'w'), encoding='utf-8', indent=1)
        return start_next_part(state_name, state, part, a.dry_run)

    base = int(parents[nxt]['base'])
    tid = parents[nxt]['tid']
    log('点亮 %s -> 推进到 %s (base=%d tid=%s)' % (grp, nxt, base, tid))

    old_done = sorted(set(state.get('done', [])))
    old_active = state.get('active')
    state_changed = (old_done != done or old_active != nxt)
    state.update({'done': done, 'active': nxt})
    to_push = []
    if state_changed:
        state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
        if not a.dry_run:
            json.dump(state, open(sp, 'w'), ensure_ascii=False, indent=1)
        to_push.append(state_name)
    wf_t = 'sweep-%s-%s.yml' % (nxt, tag)
    if not os.path.exists(os.path.join(WD, '.github/workflows', wf_t)):
        log('缺少 workflow %s（应本地预生成）' % wf_t)

    bootstrapped = False
    ids_p = os.path.join(WD, 'all_%s_ids_%s.json' % (nxt, tag))
    if os.path.exists(ids_p):
        try:
            bootstrapped = len(json.load(open(ids_p))) >= 2000
        except Exception:
            bootstrapped = False

    if not commit_push(to_push, 'chore(%s): advance %s -> %s' % (tag, grp, nxt), a.dry_run):
        log('commit_push 失败，放弃 dispatch（下轮会重试）')
        wf_self = os.environ.get('P2M_WORKFLOW', '').strip() or ('sweep-%s-%s.yml' % (grp, tag))
        try:
            ok_retry = gh_dispatch(wf_self, {'max_chunks': '96'})
            log('commit_push 失败 -> 补 dispatch %s 下轮重试，ok=%s' % (wf_self, ok_retry))
        except Exception as e:
            log('补 dispatch 失败 %r' % (e,))
        return 1

    if a.dry_run:
        log('[dry] dispatch=%s' % ('sweep' if bootstrapped else 'bootstrap'))
        return 0

    time.sleep(5)
    ok = True
    if bootstrapped:
        if not a.force and wf_has_active_run(wf_t):
            log('%s 已有 active run，跳过重复 dispatch' % wf_t)
        else:
            ok = gh_dispatch(wf_t, {})
            log('%s 已 bootstrap -> dispatch sweep，ok=%s' % (nxt, ok))
    else:
        boot_wf = 'bootstrap-part%d.yml' % pnum
        if not a.force and wf_has_active_run(boot_wf):
            log('%s 已有 active run，跳过重复 dispatch' % boot_wf)
        else:
            ok = gh_dispatch(boot_wf, {'grp': nxt})
            log('%s 未 bootstrap -> dispatch %s，ok=%s' % (nxt, boot_wf, ok))

    if not a.dry_run:
        for _ in range(40):
            if not wf_has_active_run('kaggle-p8-fleet.yml'):
                break
            time.sleep(15)
        ok_s = gh_dispatch('kaggle-p8-fleet.yml', {'grp': grp, 'action': 'stop', 'tag': tag})
        log('%s dispatch kaggle fleet stop，ok=%s' % (grp, ok_s))
        for _ in range(40):
            time.sleep(15)
            if not wf_has_active_run('kaggle-p8-fleet.yml'):
                break

    marker = '%s_kaggle_%s.json' % (tag, nxt)
    plan_p = os.path.join(WD, 'chunk_plan_%s_%s.json' % (nxt, tag))
    if not (bootstrapped and os.path.exists(plan_p)):
        log('%s 尚未 bootstrap（%s 未入库）-> 不推 Kaggle fleet' % (nxt, os.path.basename(plan_p)))
    elif not os.path.exists(os.path.join(WD, marker)):
        if not a.force and wf_has_active_run('kaggle-p8-fleet.yml'):
            log('kaggle-p8-fleet.yml 已有 active run，跳过重复 dispatch')
        else:
            ok_k = gh_dispatch('kaggle-p8-fleet.yml', {'grp': nxt, 'action': 'start', 'tag': tag})
            log('%s dispatch kaggle-p8-fleet，ok=%s' % (nxt, ok_k))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
