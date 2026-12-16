#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 主流水线：单个战区 k（默认从 argv）= 25 块。
阶段：certs -> publish -> prove -> sketch -> commit state -> trigger next。
所有状态进 state/ 目录由 git 持久化，断点续跑。
"""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2m_ci_api import g, post, submit_solution

WD = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(WD, 'state')
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
B0, PER, NB = 52999000, 25, 20

sys.path.insert(0, WD)
from p2m_gen import SPM3, EV


def log(msg):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), msg), flush=True)


def zrange(k):
    lo = B0 + k * PER
    return lo, lo + PER


def zblocks(k):
    lo, _ = zrange(k)
    return list(range(lo, lo + PER))


# ---------------- state ----------------
def st_path(k):
    return os.path.join(STATE_DIR, 'z%d.json' % k)


def load_st(k):
    p = st_path(k)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_st(k, st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(st_path(k), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------------- stage 1: certificates ----------------
def finok(pos, end, M):
    if pos >= end:
        return True
    d = end - pos
    em = EV % (1 << d)
    return (M & em) == em


def maskok(M, d):
    em = EV % (1 << d)
    return (M & em) == em


def repair_tail(D):
    recs = [tuple(x) for x in D['recs']]
    certs = {int(kk): v for kk, v in D['certs'].items()}
    start, end = D['start'], D['end']
    M, pos = 0, start - 8192
    for d, q in recs:
        M = (M >> d) | SPM3
        pos = q + 3
    if finok(pos, end, M):
        return 0, recs
    q0 = recs[-1][1] if recs else None

    def walk2(pos2, M2, last, depth):
        if finok(pos2, end, M2):
            return []
        if depth >= 6:
            return None
        cand = []
        for q in certs:
            if q <= last or q < pos2 or q > pos2 - 3 + 5567:
                continue
            dd = q - pos2 + 3
            if maskok(M2, dd):
                cand.append((q, dd))
        cand.sort(reverse=True)
        for q, dd in cand[:120]:
            M3 = (M2 >> dd) | SPM3
            pos3 = q + 3
            if finok(pos3, end, M3):
                return [(dd, q)]
            sub = walk2(pos3, M3, q, depth + 1)
            if sub is not None:
                return [(dd, q)] + sub
        return None

    extra = walk2(pos, M, q0, 0)
    if extra is None:
        raise RuntimeError('tail repair failed block %d' % D['B'])
    for dd, q in extra:
        assert q in certs
        recs.append((dd, q))
        M = (M >> dd) | SPM3
        pos = q + 3
    D['recs'] = [[dd, q] for dd, q in recs]
    D['finalM'] = hex(M)
    D['finalpos'] = pos
    return len(extra), recs


def run_py(script, arg):
    r = subprocess.run([sys.executable, os.path.join(WD, script), str(arg)], cwd=WD,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    if r.returncode != 0:
        raise RuntimeError('%s %s exit=%d\n%s' % (script, arg, r.returncode, out[-1200:]))
    return out


def stage_certs(k):
    st = load_st(k)
    BS = zblocks(k)
    for B in BS:
        if st.get('cert_%d' % B):
            continue
        t0 = time.time()
        wp = os.path.join(WD, 'p2m_block_%d_walk.json' % B)
        if not os.path.exists(wp):
            out = run_py('p2m_block.py', B)
            assert 'saved' in out, out[-500:]
        D = json.load(open(wp, encoding='utf-8'))
        n, recs = repair_tail(D)
        if n:
            json.dump(D, open(wp, 'w', encoding='utf-8'), ensure_ascii=False)
        for script in ('p2m_pack.py', 'p2m_emit.py', 'p2m_selfcheck.py'):
            out = run_py(script, B)
            if script == 'p2m_selfcheck.py':
                assert 'ALL CHECKS PASSED' in out, out[-800:]
        st['cert_%d' % B] = True
        save_st(k, st)
        log('  cert b=%d ok (+%d tail, %d steps, %.0fs)' % (B, n, len(recs), time.time() - t0))
    log('z%d: certs done' % k)


# ---------------- stage 2: publish ----------------
def find_tid(name):
    r = g('/theorems?q=%s&limit=10' % name)
    for t in r.get('theorems', []):
        if t.get('theorem_name') == name:
            return t.get('theorem_id') or t.get('id')
    return None


def stage_publish(k):
    st = load_st(k)
    BS = zblocks(k)
    pending = []
    for B in BS:
        key = 'pub_%d' % B
        if st.get(key):
            continue
        prob = json.load(open(os.path.join(WD, 'p2m_problem_%d.json' % B), encoding='utf-8'))
        tid = find_tid(prob['theorem_name'])
        if tid:
            st[key] = tid
            continue
        pending.append((B, prob))
    if pending:
        resp = post('/submit-problem', {'problems': [p for _, p in pending]})
        jobs = resp.get('jobs') or []
        if len(jobs) != len(pending):
            raise RuntimeError('publish jobs %d/%d %s' % (len(jobs), len(pending), resp.get('errors')))
        for (B, _), job in zip(pending, jobs):
            st['job_%d' % B] = job['job_id']
        save_st(k, st)
    # wait
    while True:
        waiting = []
        for B, _ in pending:
            key = 'pub_%d' % B
            if st.get(key):
                continue
            jid = st.get('job_%d' % B)
            if not jid:
                continue
            j = g('/publish-jobs/%s' % jid)
            s = j.get('status')
            if s in ('PUBLISHED', 'FAILED', 'ERROR'):
                st[key] = j.get('theorem_id') or 'FAIL'
                if s != 'PUBLISHED':
                    raise RuntimeError('publish failed b=%d %s' % (B, j.get('error_message')))
            else:
                waiting.append(B)
        save_st(k, st)
        if not waiting:
            break
        log('  publish waiting: %d' % len(waiting))
        time.sleep(15)
    log('z%d: published' % k)


# ---------------- stage 3: prove ----------------
def wait_terminal(sids, label):
    out = {}
    todo = dict(sids)
    while todo:
        done = []
        for kk, sid in todo.items():
            v = g('/verify?submission_id=%s' % sid)
            stt = v.get('status')
            if stt in TERM:
                out[kk] = stt
                if stt not in ('ACCEPTED', 'SKETCH_ACCEPTED'):
                    log('  !! %s %s: %s' % (kk, stt, (v.get('error_message') or '')[:200]))
                done.append(kk)
        for kk in done:
            del todo[kk]
        if todo:
            time.sleep(15)
    return out


def stage_prove(k):
    st = load_st(k)
    BS = zblocks(k)
    sids = {}
    for B in BS:
        key = 'proof_%d' % B
        if st.get(key) in ('ACCEPTED', 'SKETCH_ACCEPTED'):
            continue
        expl = ('Richstein (2001) segmented-sieve block certificate for b=%d. '
                'Machine-checked Pocklington prime walk covering every even integer in the '
                'block; verified by decide +kernel.' % B)
        sol = os.path.join(WD, 'p2m_sol_%d.lean' % B)
        sid, s = submit_solution(st['pub_%d' % B], sol, expl)
        if not sid:
            raise RuntimeError('submit fail b=%d %s' % (B, s))
        sids[str(B)] = sid
    if sids:
        out = wait_terminal(sids, 'blocks')
        for kk, stt in out.items():
            st['proof_%d' % int(kk)] = stt
        save_st(k, st)
        bad = {b: s for b, s in out.items() if s not in ('ACCEPTED', 'SKETCH_ACCEPTED')}
        if bad:
            raise RuntimeError('prove failed: %s' % bad)
    log('z%d: blocks proved' % k)


# ---------------- stage 4: warzone sketch ----------------
def stage_sketch(k):
    st = load_st(k)
    if st.get('sketch') in ('ACCEPTED', 'SKETCH_ACCEPTED'):
        log('z%d: sketch done already' % k)
        return
    BS = zblocks(k)
    wz = json.load(open(os.path.join(WD, 'warzone_ids.json'), encoding='utf-8'))['z%d' % k]
    tmpl = json.load(open(os.path.join(WD, 'p2m_problem_warzone_%d.json' % k), encoding='utf-8'))
    stmt = tmpl['formal_statement']
    j = stmt.index('theorem ')
    body = stmt[j:stmt.rindex('end Richstein2001')]
    short = 'segmented_sieve_block_witnesses_warzone_%d' % k
    body = body.replace('theorem ' + short, 'theorem solution', 1)
    body = body.replace(':= by sorry', ':= by')
    assert ':= by' in body and 'by sorry' not in body
    head = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    head += ['import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_3_part_1_lower_b%d' % B
             for B in BS]
    lines = head + ['', 'set_option maxRecDepth 200000', 'set_option maxHeartbeats 20000000', '',
                    'open scoped BigOperators Classical', '', body.rstrip()]
    ind = '  '
    for i, B in enumerate(BS[:-1]):
        nm = 'Richstein2001.segmented_sieve_block_witnesses_chunk_3_part_1_lower_b%d' % B
        lines.append(ind + 'by_cases hk%d : b < %d' % (i, B + 1))
        lines.append(ind + '· exact %s b hb (by omega) hk%d' % (nm, i))
        lines.append(ind + '·')
        ind += '  '
    nm = 'Richstein2001.segmented_sieve_block_witnesses_chunk_3_part_1_lower_b%d' % BS[-1]
    lines.append(ind + 'exact %s b hb (by omega) (by omega)' % nm)
    sol = os.path.join(WD, 'p2m_sol_warzone_%d_direct.lean' % k)
    open(sol, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    expl = ('Reduction sketch: warzone %d (25 blocks %d-%d) dispatched by nested by_cases to '
            'the 25 proved block witness theorems.' % (k, BS[0], BS[-1]))
    t0 = time.time()
    sid, s = submit_solution(wz, sol, expl)
    if not sid:
        raise RuntimeError('sketch submit fail z%d: %s' % (k, s))
    out = wait_terminal({'wz': sid}, 'sketch')
    stt = out.get('wz')
    st['sketch'] = stt
    st['sketch_secs'] = round(time.time() - t0)
    save_st(k, st)
    if stt not in ('ACCEPTED', 'SKETCH_ACCEPTED'):
        raise RuntimeError('z%d sketch %s' % (k, stt))
    log('z%d: sketch %s in %.0fs' % (k, stt, time.time() - t0))


def main():
    k = int(sys.argv[1])
    log('===== WARZONE %d (blocks %d-%d) =====' % (k, zrange(k)[0], zrange(k)[1] - 1))
    wz = json.load(open(os.path.join(WD, 'warzone_ids.json'), encoding='utf-8'))['z%d' % k]
    d = g('/theorems/%s' % wz)
    if d.get('status') == 'Proved':
        log('z%d already Proved on platform, skip' % k)
        return
    t0 = time.time()
    stage_certs(k)
    stage_publish(k)
    stage_prove(k)
    stage_sketch(k)
    log('===== WARZONE %d COMPLETE in %.0fs =====' % (k, time.time() - t0))


if __name__ == '__main__':
    main()
