#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s62 战区 CI pipeline：一个 job = 一个 chunk（20 块），chunk 1561..1585。

阶段：
  0. 节点已 Proved 则跳过
  1. certs：20 块各自完备 make_cert + 紧凑覆盖（R23/f15/a2/k2）+ 打包 + 位级回归
  2. emit：合并 20 块生成 ~997KB solution
  3. prove：提交 verify，等待终态
  4. state：写 state/s62c<chunk>.json

用法: python p2m_chunk_pipeline_s62.py <chunk>   # 1561..1585
"""
import json, os, sys, subprocess, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, submit_solution

PY = sys.executable
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
STATE_DIR = os.path.join(WD, 'state')
NODES = os.path.join(WD, 'chunk_nodes_s62.json')
CH = int(sys.argv[1]) if len(sys.argv) > 1 else 1561
B0 = 52910500 + (CH - 1561) * 20
NB = 20


def log(msg):
    print('[%s][s62c%d] %s' % (time.strftime('%H:%M:%S'), CH, msg), flush=True)


def st_path():
    return os.path.join(STATE_DIR, 's62c%d.json' % CH)


def load_st():
    p = st_path()
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_st(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(st_path(), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def run(script, arg):
    env = dict(os.environ)
    env['P2M_EXT_FOK'] = '1350048048'
    r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    if r.returncode != 0:
        raise RuntimeError('%s %s exit=%d\n%s' % (script, arg, r.returncode, out[-3000:]))
    return out


def find_tid():
    nodes = json.load(open(NODES, encoding='utf-8'))
    short = 'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % CH
    return nodes.get(short)


def main():
    st = load_st()
    log('start B0=%d range=[%d,%d)' % (B0, B0, B0 + NB))

    tid = find_tid()
    if not tid:
        raise RuntimeError('chunk node not found for k%04d (B0=%d)' % (CH, B0))
    st['tid'] = tid

    # ---- stage 0: skip if node already Proved ----
    t = g('/theorems/' + tid)
    if t.get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['skipped'] = 'already Proved'
        save_st(st)
        log('node already Proved, skip all stages')
        return

    # ---- stage 1: certs (20 blocks) ----
    if not st.get('certs_done'):
        t0 = time.time()
        from concurrent.futures import ThreadPoolExecutor

        def block_job(B):
            wp = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
            msg = 'B%d cached' % B
            if not os.path.exists(wp):
                out = run('p2m_block_cover_fast.py', B)
                key = [l for l in out.splitlines() if 'after prune' in l]
                msg = 'B%d %s' % (B, key[-1].strip() if key else 'done')
            run('p2m_pack_tight23.py', B)
            return msg

        with ThreadPoolExecutor(max_workers=4) as ex:
            for msg in ex.map(block_job, range(B0, B0 + NB)):
                log(msg)
        st['certs_done'] = True
        st['certs_secs'] = round(time.time() - t0)
        save_st(st)
        log('certs done in %ds' % st['certs_secs'])

    # ---- stage 2: emit ----
    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % B0)
    if not os.path.exists(sol) or st.get('resubmit'):
        out = run('emit_cover20_tight_ext2.py', B0)
        log(out.strip().splitlines()[-1])
        nb = os.path.getsize(sol)
        if nb > 1048576:
            raise RuntimeError('solution too large: %d bytes' % nb)
        st['bytes'] = nb
        st.pop('resubmit', None)
        save_st(st)

    # ---- stage 3: prove ----
    if st.get('status') not in TERM:
        expl = ('Direct certificate for 20 consecutive blocks %d-%d: a minimum '
                'covering set of Pocklington-certified primes q (complete divisor '
                'search, R<2^23, f<2^15), packed in a compact 38+19 bit layout and '
                'replayed by twenty decide +kernel segments; solution follows by '
                'RSFrame.block_of_cov.' % (B0, B0 + NB - 1))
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
