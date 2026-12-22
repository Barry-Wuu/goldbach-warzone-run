#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分片驱动：把 plan 里的 chunk 切成 N 片，每个 runner 跑一片。

用法:
    python p2m_run_shard.py <shard> <nshards>

分片规则：按 plan 的 key 排序后**连续切片**（每个 runner 拿到一段连续的块区间，
证书生成共享基准素数表的命中率更高）。单个 chunk 失败不中断整片。
"""
import json, os, subprocess, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
PLAN = os.path.join(WD, os.environ.get('P2M_PLAN', 'chunk_plan_grp24.json'))
WORKERS = os.environ.get('P2M_WORKERS', '4')


def log(*a):
    print('[shard %s] %s' % (time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a)),
          flush=True)


def main():
    shard = int(sys.argv[1])
    nshards = int(sys.argv[2])
    plan = json.load(open(PLAN, encoding='utf-8'))
    keys = sorted(plan.keys())
    # 只跑还没 Proved 的（省掉重算）——并发查，别一个一个串行等
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, WD)
    from p2m_ci_api import g

    def st_of(k):
        try:
            return g('/theorems/' + plan[k]['tid']).get('status')
        except Exception:
            return 'ERR'

    with ThreadPoolExecutor(max_workers=16) as ex:
        sts = list(ex.map(st_of, keys))
    todo = [k for k, s in zip(keys, sts) if s != 'Proved']
    per = (len(todo) + nshards - 1) // nshards
    mine = todo[shard * per:(shard + 1) * per]
    log('shard %d/%d: 待证 %d -> 本片 %d (%s .. %s)'
        % (shard, nshards, len(todo), len(mine),
           mine[0] if mine else '-', mine[-1] if mine else '-'))
    ok = fail = 0
    for i, k in enumerate(mine):
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(WD, 'p2m_chunk_pipeline_fast.py'),
                            k, WORKERS], cwd=WD)
        dt = time.time() - t0
        if r.returncode == 0:
            ok += 1
            log('  [%d/%d] %s ok (%.0fs)' % (i + 1, len(mine), k, dt))
        else:
            fail += 1
            log('  [%d/%d] %s FAIL rc=%d (%.0fs)' % (i + 1, len(mine), k, r.returncode, dt))
    log('本片结束：ok=%d fail=%d' % (ok, fail))


if __name__ == '__main__':
    main()
