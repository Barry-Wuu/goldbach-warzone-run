#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速并行版 chunk pipeline：20 个块并行 + 快因子分解（p2m_fastfactor）。

与 p2m_chunk_pipeline_gen.py 的唯一差别是 stage1 用线程池并发跑各块
（每块是独立子进程，互不影响），输出与串行版逐字节一致。
用法: python p2m_chunk_pipeline_par.py <plan_key> [workers]
"""
import json, os, sys, subprocess, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, submit_solution

PY = sys.executable
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
STATE_DIR = os.path.join(WD, 'state')
PLAN = os.path.join(WD, os.environ.get('P2M_PLAN', 'chunk_plan_grp17.json'))
KEY = sys.argv[1]
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 4
NB = 20
NL = '\n'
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


def block_job(B):
    wp = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
    msg = 'B%d cached' % B
    if not os.path.exists(wp):
        out = run('p2m_block_cover_fast.py', B)
        key = [l for l in out.splitlines() if 'after prune' in l]
        msg = 'B%d %s' % (B, key[-1].strip() if key else 'done')
    run('p2m_pack_tight23.py', B)   # 无论是否缓存，都必须打包
    return msg


def main():
    plan = json.load(open(PLAN, encoding='utf-8'))
    info = plan[KEY]
    tid = info['tid']
    B0 = info['b0']
    st = load_st()
    st['tid'] = tid
    log('start B0=%d range=[%d,%d) workers=%d' % (B0, B0, B0 + NB - 1, WORKERS))

    t = g('/theorems/' + tid)
    if t.get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['skipped'] = 'already Proved'
        save_st(st)
        log('node already Proved, skip')
        return

    if not st.get('certs_done'):
        t0 = time.time()
        blocks = list(range(B0, B0 + NB))
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            for msg in ex.map(block_job, blocks):
                log(msg)
        st['certs_done'] = True
        st['certs_secs'] = round(time.time() - t0)
        save_st(st)
        log('certs done in %ds' % st['certs_secs'])

    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % B0)
    if not os.path.exists(sol) or st.get('resubmit'):
        t1 = time.time()
        out = run('emit_cover20_tight_ext2.py', B0)
        log(out.strip().splitlines()[-1])
        nb = os.path.getsize(sol)
        if nb > 1048576:
            raise RuntimeError('solution too large: %d bytes' % nb)
        st['bytes'] = nb
        import hashlib
        st['md5'] = hashlib.md5(open(sol, 'rb').read()).hexdigest()
        # 投递前自检：本地重放一遍，省下平台的验证额度
        vr = subprocess.run([PY, os.path.join(WD, 'verify_sol.py'), sol], cwd=WD,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        vout = vr.stdout.decode('utf-8', 'replace')
        if vr.returncode != 0:
            raise RuntimeError('local replay check failed:\n' + vout[-2000:])
        log('local replay check OK')
        st['emit_secs'] = round(time.time() - t1)
        st.pop('resubmit', None)
        save_st(st)

    expl = ('Direct certificate for 20 consecutive blocks %d-%d: a minimum '
            'covering set of Pocklington-certified primes q (complete divisor '
            'search, R<2^23, f<2^15), packed in a compact 39+19 bit layout and '
            'replayed by twenty decide +kernel segments; solution follows by '
            'RSFrame.block_of_cov.' % (B0, B0 + NB - 1))
    MAX_TRY = 3
    try_no = st.get('try', 0)
    # NOWAIT 模式：只短轮询一小会，拿到早期错误就处理；否则直接退出，
    # 平台侧继续验证，runner 立刻释放给下一个 chunk。
    NOWAIT = int(os.environ.get('P2M_NOWAIT', '1'))
    WAIT_SEC = int(os.environ.get('P2M_WAIT_SEC', '150'))
    t0 = time.time()
    while st.get('status') not in TERM:
        if st.get('sid') is None or st.get('status') in ('ERROR', 'FAILED', 'RETRY'):
            # 协作幂等：重投前先查节点——在证中途被别人证完的直接视为已完成
            t2 = g('/theorems/' + tid)
            if t2.get('status') == 'Proved':
                st['status'] = 'ACCEPTED'
                st['skipped'] = 'proved by others mid-flight'
                save_st(st)
                log('node proved by another session mid-flight -> done')
                break
            if try_no >= MAX_TRY:
                raise RuntimeError('give up after %d tries: %s'
                                   % (try_no, (st.get('error') or '')[:300]))
            try_no += 1
            st['try'] = try_no
            st.pop('sid', None)
            sid, status = submit_solution(tid, sol, expl)
            if not sid:
                raise RuntimeError('submit failed: %s' % status)
            st['sid'] = sid
            st['status'] = 'PENDING'
            save_st(st)
            log('submitted %s (try %d)' % (sid, try_no))
            t0 = time.time()
        v = g('/verify?submission_id=' + st['sid'])
        s2 = v.get('status')
        if s2 and s2 != st.get('status'):
            st['status'] = s2
            save_st(st)
            log('status %s' % s2)
        if NOWAIT and (time.time() - t0) > WAIT_SEC:
            log('NOWAIT: leave verification to platform (status %s)' % st.get('status'))
            st['status'] = 'SUBMITTED'
            save_st(st)
            break
        if s2 in TERM:
            if s2 == 'ACCEPTED':
                st['secs'] = round(time.time() - t0)
                save_st(st)
                log('ACCEPTED in %ds' % st['secs'])
                break
            st['error'] = (v.get('error_message') or '')[:1500]
            if s2 in ('ERROR', 'FAILED'):
                # 平台侧瞬时错误（排队超时等）：换个 submission id 重投
                st['status'] = 'RETRY'
                save_st(st)
                log('transient %s -> resubmit: %s' % (s2, st['error'][:200]))
                time.sleep(10)
                continue
            save_st(st)
            raise RuntimeError('%s: %s' % (s2, st['error'][:300]))
        time.sleep(15)

    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if summ:
        with open(summ, 'a', encoding='utf-8') as f:
            f.write('### chunk %s' % KEY + NL + NL)
            f.write('- blocks: %d-%d' % (B0, B0 + NB - 1) + NL)
            f.write('- solution bytes: %s' % st.get('bytes') + NL)
            f.write('- md5: %s' % st.get('md5') + NL)
            f.write('- certs secs: %s' % st.get('certs_secs') + NL)
            f.write('- tries: %s' % st.get('try', 1) + NL)
            f.write('- verdict: %s' % st.get('status') + NL)


if __name__ == '__main__':
    main()
