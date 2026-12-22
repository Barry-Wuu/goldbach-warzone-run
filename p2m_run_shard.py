#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分片驱动：把 plan 里的 chunk 切成 N 片，每个 runner 跑一片。

分片规则（**必须稳定**）：
    按 plan 的 key 排序后**连续切片**（每个 runner 拿到一段连续的块区间，
    证书生成共享基准素数表的命中率更高）。

    注意：切片一定要基于**完整 plan**，而不是「还没 Proved 的子集」。
    后启动的 job 如果按剩余子集切片，会和先启动的 job 抢同一批 chunk，
    既浪费算力又可能同时向同一个节点提交证明。

单个 chunk 失败不中断整片。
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
    # '__links__' 这类元信息键不是 chunk，跳过
    keys = sorted(k for k in plan.keys() if not k.startswith('__'))
    # P2M_SORT=b0-desc：从**高 b0 往低**做。
    # 用途：另一条腿（Kaggle 舰队）从低 b0 往高推，两条腿在同一个 plan 上
    # 交错取活。若两边都从低 b0 开始，会在同一个 chunk 上撞车
    # （两边同时生成同一份证书、同时向同一个节点提交，白白浪费一半算力）。
    if os.environ.get('P2M_SORT') == 'b0-desc':
        keys = sorted(keys, key=lambda k: -int(plan[k].get('b0', 0)))
    # 稳定切片：基于完整 plan 的 key 列表
    per = (len(keys) + nshards - 1) // nshards
    mine = keys[shard * per:(shard + 1) * per]
    log('shard %d/%d: plan %d 条 -> 本片 %d (%s .. %s)'
        % (shard, nshards, len(keys), len(mine),
           mine[0] if mine else '-', mine[-1] if mine else '-'))
    if not mine:
        log('本片为空，退出')
        return

    # 并发查状态，已 Proved 的直接跳过
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, WD)
    from p2m_ci_api import g

    def st_of(k):
        try:
            return g('/theorems/' + plan[k]['tid']).get('status')
        except Exception:
            return 'ERR'

    with ThreadPoolExecutor(max_workers=12) as ex:
        sts = list(ex.map(st_of, mine))
    todo = [k for k, s in zip(mine, sts) if s != 'Proved']
    log('本片 %d 条，其中 %d 条待证' % (len(mine), len(todo)))
    ok = fail = skip = 0
    for i, k in enumerate(todo):
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(WD, 'p2m_chunk_pipeline_fast.py'),
                            k, WORKERS], cwd=WD)
        dt = time.time() - t0
        if r.returncode == 0:
            ok += 1
            log('  [%d/%d] %s ok (%.0fs)' % (i + 1, len(todo), k, dt))
        else:
            fail += 1
            log('  [%d/%d] %s FAIL rc=%d (%.0fs)' % (i + 1, len(todo), k, r.returncode, dt))
    log('本片结束：ok=%d fail=%d skip=%d' % (ok, fail, len(mine) - len(todo)))


if __name__ == '__main__':
    main()
