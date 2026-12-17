#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI chunk pipeline：一个 job = 一个 chunk（20 块）。

阶段：
  1. certs  : 20 块各自最小覆盖集 walk + 紧凑打包 + 位级回归
  2. emit   : 合并 20 块生成 ~986KB solution
  3. publish: 若 chunk 节点不存在则创建（通常已由本地预建）
  4. prove  : 提交 verify，等待终态
  5. state  : 写 state/c<chunk>.json

用法: python p2m_chunk_pipeline.py <chunk>   # chunk 986..1009
"""
import json, os, sys, subprocess, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post, submit_solution

PY = sys.executable
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
STATE_DIR = os.path.join(WD, 'state')
NODES = os.path.join(WD, 'chunk_nodes.json')
CH = int(sys.argv[1]) if len(sys.argv) > 1 else 986
B0 = 52900000 + (CH - 985) * 20
NB = 20


def log(msg):
    print('[%s][c%d] %s' % (time.strftime('%H:%M:%S'), CH, msg), flush=True)


def st_path():
    return os.path.join(STATE_DIR, 'c%d.json' % CH)


def load_st():
    p = st_path()
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_st(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(st_path(), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def run(script, arg):
    r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    if r.returncode != 0:
        raise RuntimeError('%s %s exit=%d\n%s' % (script, arg, r.returncode, out[-2000:]))
    return out


def find_tid():
    nodes = json.load(open(NODES, encoding='utf-8')) if os.path.exists(NODES) else {}
    short = 'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % CH
    tid = nodes.get(short)
    if tid and not str(tid).startswith(('JOB:', 'FAIL:')):
        return tid
    name = 'Richstein2001.' + short
    q = g('/search?q=%d' % B0)
    for t in q.get('theorems', []):
        if t.get('theorem_name') == name:
            return t['id']
    return None


def main():
    st = load_st()
    log('start B0=%d range=[%d,%d)' % (B0, B0, B0 + NB))

    # ---- stage 0: skip if node already Proved ----
    tid0 = find_tid()
    if tid0 and g('/theorems/' + tid0).get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['tid'] = tid0
        st['skipped'] = 'already Proved'
        save_st(st)
        log('node already Proved, skip all stages')
        return

    # ---- stage 1: certs (20 blocks) ----
    if not st.get('certs_done'):
        t0 = time.time()
        for B in range(B0, B0 + NB):
            wp = os.path.join(WD, 'p2m_block_%d_walk.json' % B)
            if not os.path.exists(wp):
                out = run('p2m_block_cover23.py', B)
                key = [l for l in out.splitlines() if 'after prune' in l]
                log('B%d %s' % (B, key[-1].strip() if key else 'done'))
            run('p2m_pack_tight23.py', B)
        st['certs_done'] = True
        st['certs_secs'] = round(time.time() - t0)
        save_st(st)
        log('certs done in %ds' % st['certs_secs'])

    # ---- stage 2: emit ----
    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % B0)
    if not os.path.exists(sol) or st.get('resubmit'):
        out = run('emit_cover20_tight.py', B0)
        log(out.strip().splitlines()[-1])
        nb = os.path.getsize(sol)
        if nb > 1048576:
            raise RuntimeError('solution too large: %d bytes' % nb)
        st['bytes'] = nb
        st.pop('resubmit', None)
        save_st(st)

    # ---- stage 3: find node ----
    tid = find_tid()
    if not tid:
        raise RuntimeError('chunk node not found for k%04d (B0=%d)' % (CH, B0))
    st['tid'] = tid
    log('node %s' % tid)
    t = g('/theorems/' + tid)
    if t.get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['skipped'] = 'already Proved'
        save_st(st)
        log('already Proved, skip')
        return

    # ---- stage 4: prove ----
    if st.get('status') not in TERM:
        expl = ('Direct certificate for 20 consecutive blocks %d-%d: a minimum '
                'covering set of Pocklington-certified primes q, packed in a '
                'compact 38+19 bit layout and replayed by twenty decide +kernel '
                'segments; solution follows by RSFrame.block_of_cov.' % (B0, B0 + NB - 1))
        sid, status = submit_solution(tid, sol, expl)
        if not sid:
            raise RuntimeError('submit failed: %s' % status)
        st['sid'] = sid
        st['status'] = 'PENDING'
        save_st(st)
        log('submitted %s' % sid)

    t0 = time.time()
    while st.get('status') not in TERM:
        v = g('/verify?submission_id=' + st['sid'])
        s = v.get('status')
        if s and s != st.get('status'):
            st['status'] = s
            save_st(st)
            log('status %s' % s)
        if s in TERM:
            if s != 'ACCEPTED':
                st['error'] = (v.get('error_message') or '')[:1500]
                save_st(st)
                raise RuntimeError('%s: %s' % (s, st['error'][:300]))
            st['secs'] = round(time.time() - t0)
            save_st(st)
            log('ACCEPTED in %ds' % st['secs'])
            break
        time.sleep(15)


if __name__ == '__main__':
    main()
