#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地证明工人：CI 太慢时，本地直接把 chunk 证完。

做三件事（与 CI 流水线同构，但跑在本机，不受 runner 排队拖累）：
  1. 从 chunk_plan 里挑还没证、平台在飞的 chunk（每块 20 个 block 的直接证书）
  2. 本地算证书 -> 打包 -> 生成 ~1MB Lean 解 -> 本地回放自检 -> POST /verify 提交
  3. 轮询裁决；ACCEPTED 的记入 proved 缓存；顺带在 chunk 证满时给 link 补归约 sketch

用法：
  python p2m_local_worker.py --zone grp04 --base 52120000 \
      --plan chunk_plan_grp04.json --ids all_grp04_ids.json \
      --links grp04_open_links.json --workers 2 --rounds 5 --submit
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, submit_solution

NB = 20


def log(*a):
    print('[worker %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def sh(cmd, timeout=600):
    env = dict(os.environ)
    env['P2M_EXT_FOK'] = '1350048048'
    try:
        r = subprocess.run(cmd, cwd=WD, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=timeout)
        return r.returncode, r.stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired:
        return 124, 'timeout'


def chunk_files(b0):
    return [os.path.join(WD, 'p2m_block_%d_walk23.json' % (b0 + i)) for i in range(NB)]


def build_solution(b0):
    """算证书 -> 打包 -> emit -> 本地回放自检。返回 (ok, md5, bytes, msg)"""
    blocks = list(range(b0, b0 + NB))

    def cert(B):
        wp = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
        if os.path.exists(wp):
            return True
        rc, out = sh(['python3', 'p2m_block_cover_fast.py', str(B)], timeout=300)
        if rc != 0:
            log('cert %d FAILED: %s' % (B, out[-200:]))
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as ex:
        ok = list(ex.map(cert, blocks))
    if not all(ok):
        return False, None, 0, 'cert 失败'
    for B in blocks:
        rc, out = sh(['python3', 'p2m_pack_tight23.py', str(B)], timeout=120)
        if rc != 0:
            return False, None, 0, 'pack %d 失败: %s' % (B, out[-120:])
    rc, out = sh(['python3', 'emit_cover20_tight_ext2.py', str(b0)], timeout=900)
    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % b0)
    if rc != 0 or not os.path.exists(sol):
        return False, None, 0, 'emit 失败: %s' % out[-200:]
    nb = os.path.getsize(sol)
    if nb > 1048576:
        return False, None, nb, 'solution 超过 1MB 上限'
    import hashlib
    md5 = hashlib.md5(open(sol, 'rb').read()).hexdigest()
    rc, out = sh(['python3', 'verify_sol.py', sol], timeout=900)
    if rc != 0:
        return False, md5, nb, '本地回放自检失败: %s' % out[-200:]
    return True, md5, nb, 'ok'


def cleanup(b0):
    for i in range(NB):
        for suf in ('_walk23.json', '_packed.json'):
            p = os.path.join(WD, 'p2m_block_%d%s' % (b0 + i, suf))
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % b0)
    if os.path.exists(sol):
        try:
            os.remove(sol)
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zone', required=True)
    ap.add_argument('--part', default='part_3')
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--plan', required=True)
    ap.add_argument('--ids', required=True)
    ap.add_argument('--links', default='')
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--max-per-round', type=int, default=6)
    ap.add_argument('--submit', action='store_true')
    ap.add_argument('--from-end', action='store_true', help='从计划队尾取任务，避开 CI 抢同一批')
    ap.add_argument('--wait-verdict', type=int, default=0)
    ap.add_argument('--state', default='')
    a = ap.parse_args()

    plan = json.load(open(os.path.join(WD, a.plan), encoding='utf-8'))
    ids = json.load(open(os.path.join(WD, a.ids), encoding='utf-8'))
    state_path = os.path.join(WD, a.state or ('local_state_%s.json' % a.zone))
    try:
        st = json.load(open(state_path, encoding='utf-8'))
    except Exception:
        st = {}
    log('plan %d 条，ids %d 条，state %d 条' % (len(plan), len(ids), len(st)))

    # 待办：按 chunk 号排序，跳过状态里已 ACCEPTED 的
    todo = []
    for key, e in sorted(plan.items()):
        rec = st.get(key) or {}
        if rec.get('status') in ('ACCEPTED', 'Proved'):
            continue
        if rec.get('status') == 'PENDING' and rec.get('sid'):
            continue
        todo.append((key, e))
    if a.from_end:
        todo = todo[::-1]
    log('待办 %d 个 chunk（%s）' % (len(todo), '从队尾取' if a.from_end else '从头取'))

    for rnd in range(a.rounds):
        if not todo:
            break
        batch = todo[:a.max_per_round]
        todo = todo[a.max_per_round:]
        for key, e in batch:
            b0 = int(e['b0'])
            tid = e['tid']
            # 平台上是否已有在飞的提交（避免和 CI 撞车）
            try:
                subs = g('/theorems/%s/submissions?limit=5' % tid).get('submissions') or []
            except Exception:
                subs = []
            if any(x.get('status') == 'PENDING' for x in subs):
                log('%s 平台已有在飞提交，跳过' % key)
                continue
            if any(x.get('status') == 'ACCEPTED' for x in subs):
                log('%s 已证，跳过' % key)
                st[key] = {'status': 'ACCEPTED'}
                continue
            t0 = time.time()
            ok, md5, nb, msg = build_solution(b0)
            log('%s build %s（%.0fs, %s bytes）' % (key, msg, time.time() - t0, nb))
            if not ok:
                st[key] = {'status': 'BUILD_FAIL', 'msg': msg[:200]}
                continue
            # 构建期间（3.8 分钟）CI 可能已经提交了同一个 chunk -> 再查一次平台
            try:
                subs2 = g('/theorems/%s/submissions?limit=5' % tid).get('submissions') or []
            except Exception:
                subs2 = []
            if any(x.get('status') in ('PENDING', 'ACCEPTED', 'SKETCH_ACCEPTED') for x in subs2):
                log('%s 平台已有提交（%s），本地不重复交' % (key, [x.get('status') for x in subs2][:1]))
                st[key] = {'status': 'ACCEPTED' if any(x.get('status') in ('ACCEPTED', 'SKETCH_ACCEPTED') for x in subs2) else 'PENDING', 'b0': b0, 'tid': tid}
                cleanup(b0)
                continue
            sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % b0)
            if a.submit:
                expl = ('Direct certificate for 20 consecutive blocks %d-%d: a minimum '
                        'covering set of Pocklington-certified primes q (complete divisor '
                        'search, R<2^23, f<2^15), packed in a compact 39+19 bit layout and '
                        'replayed by twenty decide +kernel segments; solution follows by '
                        'RSFrame.block_of_cov.' % (b0, b0 + NB - 1))
                try:
                    sid, status = submit_solution(tid, sol, expl)
                except Exception as e:
                    log('%s submit 异常 %r' % (key, e))
                    sid = None
                if sid:
                    st[key] = {'status': 'PENDING', 'sid': sid, 'md5': md5, 'bytes': nb,
                               'b0': b0, 'tid': tid}
                    log('%s submitted %s' % (key, sid))
                else:
                    log('%s submit 失败 %s' % (key, status))
            cleanup(b0)
            try:
                json.dump(st, open(state_path, 'w'), indent=1, sort_keys=True)
            except Exception:
                pass
        # 轮询在飞提交的裁决
        if a.wait_verdict:
            for key in list(st.keys()):
                rec = st.get(key) or {}
                if rec.get('status') != 'PENDING':
                    continue
                try:
                    v = g('/verify?submission_id=' + rec['sid'])
                except Exception:
                    continue
                s2 = v.get('status')
                if s2 and s2 != rec.get('status'):
                    rec['status'] = s2
                    log('%s -> %s' % (key, s2))
                    if s2 in ('ACCEPTED', 'SKETCH_ACCEPTED'):
                        rec['status'] = 'ACCEPTED'
                    if s2 in ('ERROR', 'FAILED', 'REJECTED', 'CE', 'SORRY'):
                        rec['error'] = (v.get('error_message') or '')[:300]
                    try:
                        json.dump(st, open(state_path, 'w'), indent=1, sort_keys=True)
                    except Exception:
                        pass
    log('收工：state %d 条（ACCEPTED %d）' %
        (len(st), sum(1 for v in st.values() if v.get('status') == 'ACCEPTED')))


if __name__ == '__main__':
    main()