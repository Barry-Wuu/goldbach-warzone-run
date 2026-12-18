#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 chunk 区间标题检索平台，建立「区块 -> 已证节点」真值索引。

问题背景：
  同一段区块在平台上常有多份平行节点（grp20_v2_k1926 与 grp20_k1926 等），
  父节点分解树只挂一份，其余不在树里。只看分解树会把对方已证的区块
  误判成待证，重复证明白吃平台核验额度。

解法（按标题检索）：
  每个 chunk 节点在平台上都有形如
    'Segmented sieve witnesses, blocks 52798500-52798519 (grp20 chunk 1926 of 2000)'
  的标题。用 /theorems?q=<区间前缀> 检索，会把所有**覆盖该区间前缀**的节点
  一并返回（含所有平行变体）。于是：
    * 精确区间串 '52798500-52798519' -> 该区间的全部节点（通常 1-3 条）；
    * 前缀串 'blocks 527985'       -> 一次覆盖约 25 个 chunk 的所有节点。
  只要其中任意一条是 Proved，该区块就算已证，应跳过。

用法:
    python p2m_block_search.py --zone grp20 --base 52760000 --count 2000 \
        --out block_index_grp20.json
"""
import argparse, json, os, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

TITLE_RE = re.compile(r'blocks (\d+)-(\d+)')


def log(*a):
    print('[search %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def q_compact(query, limit=100, offset=0):
    """compact 视图检索。query 需 URL 编码（区间串含空格）。"""
    qq = urllib.parse.quote(query, safe='')
    try:
        r = g('/theorems?limit=%d&view=compact&q=%s&offset=%d' % (limit, qq, offset))
    except Exception:
        return []
    return r.get('theorems') or []


def chunk_title_range(b0, nb=20):
    """chunk 区间对应的标题检索串。"""
    return '%d-%d' % (b0, b0 + nb - 1)


def search_block(b0, nb=20):
    """检索覆盖区间 [b0, b0+nb) 的所有节点。返回 [(tid, name, status, lo, hi)]。"""
    out = []
    seen = set()
    for query in (chunk_title_range(b0, nb),):
        for off in range(0, 300, 100):
            ts = q_compact(query, 100, off)
            if not ts:
                break
            for t in ts:
                title = t.get('theorem_title') or ''
                m = TITLE_RE.search(title)
                if not m:
                    continue
                lo, hi = int(m.group(1)), int(m.group(2))
                # 只认与目标区间完全一致的节点（标题区间必须吻合）
                if lo != b0 or hi != b0 + nb - 1:
                    continue
                tid = t.get('theorem_id') or t.get('id')
                if not tid or tid in seen:
                    continue
                seen.add(tid)
                out.append((tid, (t.get('theorem_name') or '').split('.')[-1],
                            t.get('status'), lo, hi))
            if len(ts) < 100:
                break
    return out


def build(zone, base, count, nb=20, workers=8, cache_name=None):
    """扫描战区所有 chunk 区间，建立索引。返回 (index, stats)。"""
    los = [base + i * nb for i in range(count)]
    log('扫描 %d 个区间（%s base=%d）' % (len(los), zone, base))
    index = {}
    proved = 0
    t0 = time.time()

    def q(b0):
        return b0, search_block(b0, nb)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for b0, nodes in ex.map(q, los):
            lst = [{'tid': t, 'name': n, 'status': s, 'hi': hi} for t, n, s, lo, hi in nodes]
            index[str(b0)] = lst
            if any(x['status'] == 'Proved' for x in lst):
                proved += 1
    log('用时 %.0fs：%d/%d 区间已证' % (time.time() - t0, proved, len(los)))
    path = os.path.join(WD, cache_name or ('block_index_%s.json' % zone))
    try:
        json.dump(index, open(path, 'w'), indent=1, sort_keys=True)
        log('写入 %s' % path)
    except Exception as e:
        log('写入失败: %r' % (e,))
    return index, {'total': len(los), 'proved': proved}


def load(cache_name=None):
    path = os.path.join(WD, cache_name or 'block_index.json')
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


def covered_by_proved(index, b0, nb=20):
    """区间 [b0, b0+nb) 是否已有 Proved 节点。返回 (bool, 节点名)。"""
    lst = index.get(str(b0)) or []
    for x in lst:
        if x.get('status') == 'Proved':
            return True, x.get('name')
    return False, None


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--zone', required=True)
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--count', type=int, required=True)
    ap.add_argument('--nb', type=int, default=20)
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--out', default=None)
    ap.add_argument('--check', nargs='*', default=[])
    ap.add_argument('--cache-only', action='store_true')
    a = ap.parse_args()
    if a.cache_only:
        idx = load(a.out)
    else:
        idx, st = build(a.zone, a.base, a.count, a.nb, a.workers, a.out)
        print(json.dumps(st))
    for i in range(0, len(a.check), 2):
        lo, hi = int(a.check[i]), int(a.check[i + 1])
        ok, nm = covered_by_proved(idx, lo, hi - lo + 1)
        print('  [%d,%d) covered=%s %s' % (lo, hi, ok, nm or ''))