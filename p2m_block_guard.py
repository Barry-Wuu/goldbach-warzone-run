#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""区块级「已证就跳过」检查。

为什么要按区块查而不只看节点状态：
  平台上同一段区块可能存在多份平行节点（历史重建、命名变体如 grp20_v2_*、
  占位残留后的 b 变体）。节点本身是 Open，不代表这段区块没人证过 ——
  兄弟节点可能早已 Proved。重复证明是纯浪费，还会挤占平台核验队列。

数据来源（两个都要，缺一不可）：
  * link 的分解树：权威，但 link 没交过 sketch 时是空的
  * plan 文件里的 tid：覆盖刚建好、还没进分解树的 chunk
同一区间可能有多个平行节点，索引按 lo 存列表，任一节点 Proved 即算该区块已证。

分工（避免每个并行 job 都做上千次请求）：
  * sweep 阶段：refresh_index() 重建索引并落盘（唯一做重活的地方）
  * chunk 阶段：load_index() 只读缓存做判断，O(1) 无网络

**为什么本守卫坚持走分解树，而不用 /theorems 检索（2026-12-18 事故）：**
  曾用区间标题检索判断 grp11 战区「平台空白」，结论完全错误 —— 该战区当时已
  100% 证完（2000 chunk + 80 link 全 Proved）。根因是检索的三个坑：
    * 长查询串（完整 theorem_name）分词后不匹配，返回 0 条；
    * 每页硬上限 100 条且按相关度排序，substring 过滤会大面积漏检；
    * 索引是快照，滞后于平台发布。
  分解树是权威来源：节点被 sketch 引用后就挂在树上，不受检索排序与分词影响。
  另见 p2m_zone_tree_scan.py（战区级普查，7 秒扫完 2080 节点）与
  p2m_block_search.py 顶部的坑位说明。
"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

RANGE_RE = re.compile(r'(\d+) <= b\) \(hhi : b < (\d+)\)')


def index_path(cache_name=None):
    return os.path.join(WD, cache_name or os.environ.get('P2M_BLOCK_INDEX', 'block_index.json'))


def link_children(tid):
    """link 的 chunk 子节点（滤掉没有 theorem_name 的定义根）。"""
    try:
        r = g('/theorems/%s/decompositions' % tid)
    except Exception:
        return []
    best = []
    for d in r.get('decompositions') or []:
        kids = [c for c in (d.get('children') or []) if c.get('theorem_name')]
        if len(kids) > len(best):
            best = kids
    return best


def node_range(tid):
    """读一个 chunk 节点的区块区间 [lo, hi) 与状态。"""
    try:
        t = g('/theorems/' + tid)
    except Exception:
        return None, None, None
    fs = ' '.join((t.get('formal_statement') or '').split())
    m = RANGE_RE.search(fs)
    if not m:
        return None, None, t.get('status')
    return int(m.group(1)), int(m.group(2)), t.get('status')


def plan_entries(plan_file):
    """从 plan 文件收集 (tid, name, b0)。"""
    out = []
    try:
        plan = json.load(open(os.path.join(WD, plan_file), encoding='utf-8'))
    except Exception:
        return out
    for key, info in plan.items():
        tid = (info or {}).get('tid')
        if not tid:
            continue
        out.append((tid, key, (info or {}).get('b0')))
    return out


def _entries(link_tids, plan_file=None):
    """收集全部 chunk 节点 (lo, hi, tid, name, status)。"""
    pairs = []
    seen = set()
    for label, tid in sorted(link_tids.items()):
        for c in link_children(tid):
            t = c.get('theorem_id')
            if t and t not in seen:
                seen.add(t)
                pairs.append((t, (c.get('theorem_name') or '').split('.')[-1], c.get('status')))
    if plan_file:
        for tid, nm, b0 in plan_entries(plan_file):
            if tid not in seen:
                seen.add(tid)
                pairs.append((tid, nm, None))
    out = []

    def q(item):
        tid, nm, st0 = item
        lo, hi, st = node_range(tid)
        return (lo, hi, tid, nm, st or st0)

    with ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(q, pairs):
            if r[0] is not None:
                out.append(r)
    return out


def refresh_index(link_tids, cache_name=None, plan_file=None):
    """重建索引并落盘。返回 (index, proved_map)。sweep 阶段用。"""
    index = {}
    for lo, hi, tid, nm, st in _entries(link_tids, plan_file):
        lst = [x for x in index.get(str(lo), []) if x.get('tid') != tid]
        lst.append({'hi': hi, 'tid': tid, 'name': nm, 'status': st})
        index[str(lo)] = lst
    try:
        json.dump(index, open(index_path(cache_name), 'w'), indent=1, sort_keys=True)
    except Exception:
        pass
    return index, proved_map(index)


def load_index(cache_name=None):
    """只读缓存（无网络）。返回 (index, proved_map)。"""
    try:
        index = json.load(open(index_path(cache_name), encoding='utf-8'))
    except Exception:
        index = {}
    return index, proved_map(index)


def proved_map(index):
    proved = {}
    for lo, lst in index.items():
        for x in lst:
            if x.get('status') == 'Proved':
                proved[int(lo)] = x
                break
    return proved


def covered_by_proved(proved, lo, hi):
    """区间 [lo,hi) 是否已被某个 Proved 节点覆盖。返回 (bool, 节点名)。"""
    for plo, info in proved.items():
        phi = info.get('hi')
        if phi is None:
            continue
        if plo <= lo and hi <= phi:
            return True, info.get('name')
    return False, None


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--links', required=True)
    ap.add_argument('--plan', default=None)
    ap.add_argument('--check', nargs='*', default=[])
    ap.add_argument('--index', default=None)
    ap.add_argument('--refresh', action='store_true')
    a = ap.parse_args()
    lts = json.load(open(a.links))
    if a.refresh:
        idx, proved = refresh_index(lts, a.index, a.plan)
    else:
        idx, proved = load_index(a.index)
    print('index lo-count %d, proved lo-count %d' % (len(idx), len(proved)))
    for i in range(0, len(a.check), 2):
        lo, hi = int(a.check[i]), int(a.check[i + 1])
        ok, nm = covered_by_proved(proved, lo, hi)
        print('  [%d,%d) covered_by_proved=%s %s' % (lo, hi, ok, nm or ''))