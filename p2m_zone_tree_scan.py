#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""战区真值普查（**分解树口径** —— 最可靠，不受检索排序/分词影响）。

为什么要有这个工具：
  `/theorems?q=` 检索有三个坑（见 p2m_block_search.py 顶部文档）：
    * 长查询串（完整 theorem_name）分词后不匹配，返回 0 条；
    * 每页硬上限 100 条且按相关度排序，substring 过滤会大面积漏检；
    * 索引是快照，滞后于平台发布。
  2026-12-18 曾因此把 **已完全收官的 grp11 战区误判成「平台空白」**，
  差点重建 2080 个已存在的节点。

这个工具走平台分解树：父节点 -> 80 link -> 2000 chunk，逐层 GET。
分解树是权威来源：节点一旦发布并被 sketch 引用，就挂在树上，不受检索排序影响。

用法：
  python p2m_zone_tree_scan.py --parent-tid <tid> [--zone grp11] [--json out.json]
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g


def log(*a):
    print('[tree %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def named_children(tid):
    """取子节点最多那份 decomposition 里的有名 children。"""
    try:
        r = g('/theorems/%s/decompositions' % tid)
    except Exception:
        return []
    best = []
    for dec in (r.get('decompositions') or []):
        kk = [c for c in (dec.get('children') or []) if c.get('theorem_name')]
        if len(kk) > len(best):
            best = kk
    return best


def node_status(tid):
    try:
        return g('/theorems/%s' % tid).get('status')
    except Exception:
        return 'ERR'


def scan(parent_tid, workers=10):
    pst = node_status(parent_tid)
    links = named_children(parent_tid)
    log('父节点 status=%s  link 数=%d' % (pst, len(links)))

    def q(c):
        kids = named_children(c['theorem_id'])
        return c, kids

    t0 = time.time()
    total_chunks = 0
    proved_chunks = 0
    link_states = Counter()
    open_links = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for c, kids in ex.map(q, links):
            link_states[c.get('status')] += 1
            if c.get('status') != 'Proved':
                open_links.append({'name': c.get('theorem_name'), 'tid': c.get('theorem_id'),
                                   'status': c.get('status'), 'chunks': len(kids)})
            total_chunks += len(kids)
            proved_chunks += sum(1 for x in kids if x.get('status') == 'Proved')
    log('link 状态 %s' % dict(link_states))
    log('chunk 总数 %d，已证 %d（用时 %.0fs）' % (total_chunks, proved_chunks, time.time() - t0))

    # 父节点自身的归约证明
    subs = []
    try:
        ss = (g('/theorems/%s/submissions?limit=20' % parent_tid) or {}).get('submissions') or []
        seen = {}
        for s in ss:
            seen[s.get('id')] = s
        subs = list(seen.values())
    except Exception:
        pass
    red = [(s.get('id'), s.get('status'), s.get('created_at'), s.get('username')) for s in subs]
    for r in red:
        log('父节点提交 %s' % (r,))

    return {
        'parent_tid': parent_tid, 'parent_status': pst,
        'links_total': len(links), 'link_states': dict(link_states),
        'open_links': open_links,
        'chunks_total': total_chunks, 'chunks_proved': proved_chunks,
        'chunks_open': total_chunks - proved_chunks,
        'parent_submissions': red,
        'scanned_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parent-tid', required=True)
    ap.add_argument('--zone', default='')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    res = scan(a.parent_tid)
    if a.zone:
        res['zone'] = a.zone
    if a.json:
        json.dump(res, open(a.json, 'w'), indent=1, ensure_ascii=False)
        log('写入 %s' % a.json)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())