#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""方案 B：快速派工 —— 直接用上一轮并行窗口里预取好的矩阵当本轮派工单。

背景（2026-12-25）
------------------
每轮 sweep 的「准备段」——区块索引增量刷新（42~112 s）+ 状态扫描 + dispatch（约 30 s）
——全在关键路径上：chunk job 必须等它跑完才能开工，轮距被它拖长。

方案 B 把这段准备搬进**与 chunk 阶段并行的窗口**（prep_next job）：
本 job 只做「复核 + 认领 + 出矩阵」三件事，关键路径压到 ~100 s。

为什么要复核
------------
预取矩阵是 ~10 min 前算的，那段时间 Kaggle 舰队（7 分片 28 核）还在出活，
预取时还 Open 的块可能已经被证掉。直接派就是重复证明：白烧 runner 时间，
还可能被平台判「已被别的 session 证过」。所以这里逐个 GET 复核一遍
（~120 个并发 12 线程，约 10~15 s），已 Proved 的直接剔除。

兜底
----
可用条目太少（< P2M_FAST_MIN_JOBS，默认 40）-> 退出码 3，
workflow 退回完整 dispatch 路径（多花 2~4 min，但不会缺派）。
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

MIN_JOBS = int(os.environ.get('P2M_FAST_MIN_JOBS', '40'))
CLAIM_TTL = int(os.environ.get('P2M_CLAIM_TTL', '600'))
GRP = os.environ.get('P2M_GRP', 'grp05')
OUT = os.path.join(WD, 'plan_run.json')
CLAIMS = os.path.join(WD, os.environ.get('P2M_CLAIMS_FILE', 'local_claims.json'))
CACHE = os.path.join(WD, os.environ.get('P2M_PROVED_CACHE', 'proved_cache.json'))


def log(*a):
    print('[fastprep %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def ids_key(plan_key):
    """'grp05_k0391' -> '0391'（与 ids/proved_cache 的键一致）。"""
    if '_k' in plan_key:
        return plan_key.rsplit('_k', 1)[1]
    return plan_key


def main():
    raw = os.environ.get('P2M_PREF_MATRIX', '').strip()
    if not raw:
        log('没有预取矩阵 -> 退回完整 dispatch')
        return 3
    try:
        todo = json.loads(raw)
    except Exception as e:
        log('预取矩阵解析失败 %r -> 退回完整 dispatch' % (e,))
        return 3
    if not isinstance(todo, list) or not todo:
        log('预取矩阵为空 -> 退回完整 dispatch')
        return 3
    log('预取矩阵 %d 项，开始复核平台状态' % len(todo))

    def q(it):
        try:
            st = g('/theorems/%s' % it.get('tid')).get('status')
        except Exception:
            st = None
        return it, st

    # 在飞块（上一轮已认领、TTL 内）不能再派一遍：那是重复证明，白烧 runner。
    now0 = time.time()
    try:
        claims = json.load(open(CLAIMS, encoding='utf-8'))
        if not isinstance(claims, dict):
            claims = {}
    except Exception:
        claims = {}
    inflight_keys = set(k for k, v in claims.items()
                        if now0 - float((v or {}).get('at', 0)) < CLAIM_TTL)
    if inflight_keys:
        log('认领表里在飞 %d 个，本轮不重复派' % len(inflight_keys))

    keep = []
    proved = []
    unknown = 0
    dup = 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        for it, st in ex.map(q, todo):
            if st == 'Proved':
                proved.append(it)
                continue
            if st is None:
                unknown += 1
                continue
            if (it.get('key') or '') in inflight_keys:
                dup += 1
                continue
            keep.append(it)
    log('复核后剩 %d 项（期间已证 %d 个剔除，状态查不到 %d 个剔除，在飞 %d 个剔除）'
        % (len(keep), len(proved), unknown, dup))
    if len(keep) < MIN_JOBS:
        log('可用条目不足 %d -> 退回完整 dispatch' % MIN_JOBS)
        return 3

    # 已证缓存：把刚证掉的这几个补进去，下一轮 dispatch 少查几十个状态
    try:
        cache = json.load(open(CACHE, encoding='utf-8'))
        if not isinstance(cache, dict):
            cache = {}
    except Exception:
        cache = {}
    for it in proved:
        cache[ids_key(it.get('key') or '')] = True
    try:
        json.dump(cache, open(CACHE, 'w', encoding='utf-8'), indent=1, sort_keys=True)
        log('已证缓存更新到 %d 条' % len(cache))
    except Exception as e:
        log('已证缓存写入失败 %r' % (repr(e)[:80],))

    # 认领表：登记本轮在做的块，让 Kaggle 舰队避开
    now = time.time()
    try:
        cur = json.load(open(CLAIMS, encoding='utf-8'))
        if not isinstance(cur, dict):
            cur = {}
    except Exception:
        cur = {}
    cur = {k: v for k, v in cur.items() if now - float(v.get('at', 0)) < CLAIM_TTL}
    for it in keep:
        cur.setdefault(it['key'], {'b0': it.get('b0', 0), 'at': now, 'by': 'ci'})
    try:
        json.dump(cur, open(CLAIMS, 'w', encoding='utf-8'), indent=1)
        log('认领表 %d 条' % len(cur))
    except Exception as e:
        log('认领表写入失败 %r' % (repr(e)[:80],))

    json.dump({'matrix': keep, 'plan': {t['key']: {'tid': t['tid'], 'b0': t['b0']} for t in keep}},
              open(OUT, 'w', encoding='utf-8'), indent=1)

    gout = os.environ.get('GITHUB_OUTPUT', '')
    if not gout:
        log('GITHUB_OUTPUT 未设置，矩阵没写出去 -> 退回完整 dispatch')
        return 3
    with open(gout, 'a', encoding='utf-8') as f:
        f.write('matrix=' + json.dumps(keep, separators=(',', ':')) + chr(10))
    log('矩阵已写入 %s（%d 项）' % (gout, len(keep)))
    return 0


if __name__ == '__main__':
    sys.exit(main())