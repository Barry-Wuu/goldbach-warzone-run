#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用 chunk pipeline（plan 驱动）：一个 job = 一个 chunk（20 块）。

用法: python p2m_chunk_pipeline_gen.py <plan_key>
plan_key 形如 grp17_k1105 / grp23_k1005，映射见 chunk_plan.json。
"""
import json, os, sys, subprocess, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, submit_solution

PY = sys.executable
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
STATE_DIR = os.path.join(WD, 'state')
PLAN = os.path.join(WD, 'chunk_plan.json')
KEY = sys.argv[1]
NB = 20
EXT_FOK = '1350048048'


def log(msg):
    print('[%s][%s] %s' % (time.strftime('%H:%M:%S'), KEY, msg), flush=True)


def st_path():
    return os.path.join(STATE_DIR, 'chunk_%s.json' % KEY)


def load_st():
    p = st_path()
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_st(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(st_path(), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def run(script, arg):
    env = dict(os.environ)
    env['P2M_EXT_FOK'] = EXT_FOK
    r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    if r.returncode != 0:
        raise RuntimeError('%s %s exit=%d\n%s' % (script, arg, r.returncode, out[-3000:]))
    return out


def cert_one(B):
    """单块：覆盖+打包。返回 (B, 摘要)。"""
    wp = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
    if not os.path.exists(wp):
        out = run('p2m_block_cover_compact.py', B)
        key = [l for l in out.splitlines() if 'after prune' in l]
        return B, (key[-1].strip() if key else 'done')
    return B, 'cached'


def certs_parallel(B0, nb):
    """并行跑 20 块的证书生成（每块一个子进程）。"""
    from concurrent.futures import ThreadPoolExecutor
    workers = int(os.environ.get('P2M_CERT_WORKERS') or min(8, (os.cpu_count() or 2)))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for B, msg in ex.map(cert_one, range(B0, B0 + nb)):
            log('B%d %s' % (B, msg))
    for B in range(B0, B0 + nb):
        run('p2m_pack_tight23.py', B)


def main():
    plan = json.load(open(PLAN, encoding='utf-8'))
    info = plan[KEY]
    tid = info['tid']
    B0 = info['b0']
    st = load_st()
    st['tid'] = tid
    log('start B0=%d range=[%d,%d)' % (B0, B0, B0 + NB))

    t = g('/theorems/' + tid)
    if t.get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['skipped'] = 'already Proved'
        save_st(st)
        log('node already Proved, skip')
        return

    if not st.get('certs_done'):
        t0 = time.time()
        certs_parallel(B0, NB)
        st['certs_done'] = True
        st['certs_secs'] = round(time.time() - t0)
        save_st(st)
        log('certs done in %ds' % st['certs_secs'])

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

    if st.get('status') not in TERM:
        expl = ('Direct certificate for 20 consecutive blocks %d-%d: a minimum '
                'covering set of Pocklington-certified primes q (complete divisor '
                'search, R<2^23, f<2^15), packed in a compact 39+19 bit layout and '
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
        # 协作幂等：等待验证期间节点可能已被其他会话证完 —— 直接标已证，继续下一项
        try:
            t3 = g('/theorems/' + tid)
        except Exception:
            t3 = {}
        if t3.get('status') == 'Proved':
            st['status'] = 'ACCEPTED'
            st['skipped'] = 'proved by others mid-flight'
            st.pop('sid', None)
            save_st(st)
            log('node proved by another session mid-flight -> done')
            break
        time.sleep(10)


if __name__ == '__main__':
    main()
