#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 chunk 区间标题检索平台，建立「区块 -> 已证节点」真值索引。

问题背景：
  同一段区块在平台上常有多份平行节点（grp20_v2_k1926 与 grp20_k1926 等），
  父节点分解树只挂一份，其余不在树里。只看分解树会把「对方已经证过的区块」
  误判成待证，重复证明白吃平台核验额度。

解法（按标题检索）：
  每个 chunk 节点在平台上都有形如
    'Segmented sieve witnesses, blocks 52798500-52798519 (grp20 chunk 1926 of 2000)'
  的标题。用 /theorems?q=<区间串> 检索，所有覆盖该区间的节点（含平行变体）
  会一并返回。只要其中任意一条是 Proved，该区块就算已证，应跳过。

性能：全量 2000 区间要 5 分钟以上，每轮 sweep 全扫太慢。
  refresh() 采用**增量**策略：只重扫「上次未证」和「刚变 Proved 附近」的区间，
  其余沿用缓存。已证区间极少回退，可以放心跳过重扫。

**检索口径的三个坑（2026-12-18 踩过，代价是误判 grp11 战区为空白）：**

1. **查询串必须是短区间串**（如 `52400000-52400019`）。
   用完整 theorem_name 查（`segmented_sieve_block_witnesses_..._grp11_s02`）
   会返回 **0 条** —— 平台对长查询串分词后不匹配。只有短片段（如 `part_3_grp11_s02`）
   才返回结果，而且结果里要**自己做 exact 过滤**，不能假设 substring 命中就是目标节点。

2. **`/theorems` 每页硬上限 100 条，且按相关度排序**。
   同一查询串换一次关键词，返回的 100 条内容就不同（新增节点会把旧节点挤出第一页）。
   任何「扫 80 个 link」的普查，若只用一页 + substring 过滤，会大面积漏检
   （实测 80 个 link 只认出 11 个，把已证战区误判成空白）。
   **可靠做法：分解树口径**（父节点 -> 80 link -> 2000 chunk，逐层 GET）——
   父树是权威来源，不受检索排序影响。

3. **索引是快照，会滞后于平台发布**。
   平台发布 chunk 节点后，检索要过一段时间才可见；建索引时全空不代表战区真的空白。
   所以「索引说未证」不能直接推出「平台没有已证节点」，必须用分解树复核。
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


def load(cache_name=None):
    path = os.path.join(WD, cache_name or 'block_index.json')
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


def save(index, cache_name=None):
    path = os.path.join(WD, cache_name or 'block_index.json')
    try:
        json.dump(index, open(path, 'w'), indent=1, sort_keys=True)
        return True
    except Exception:
        return False


def _is_proved(lst):
    return any(x.get('status') == 'Proved' for x in (lst or []))


def refresh(zone, base, count, nb=20, workers=8, cache_name=None):
    """**增量**刷新索引。

    只重扫「缓存里没有」或「缓存里未证」的区间；已证的区间沿用缓存
    （已证几乎不会回退）。这样每轮只花未证区间的检索时间。
    """
    cache_name = cache_name or ('block_index_%s.json' % zone)
    index = load(cache_name)
    los = [base + i * nb for i in range(count)]
    todo = []
    for b0 in los:
        lst = index.get(str(b0))
        if lst is None or not _is_proved(lst):
            todo.append(b0)
    log('区间 %d 个：需重扫 %d，已证缓存 %d' % (len(los), len(todo), len(los) - len(todo)))
    t0 = time.time()

    def q(b0):
        return b0, search_block(b0, nb)

    if todo:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for b0, nodes in ex.map(q, todo):
                index[str(b0)] = [{'tid': t, 'name': n, 'status': s, 'hi': hi}
                                 for t, n, s, lo, hi in nodes]
    save(index, cache_name)
    proved = sum(1 for b0 in los if _is_proved(index.get(str(b0))))
    log('用时 %.0fs：%d/%d 区间已证（缓存 %s）' % (time.time() - t0, proved, len(los), cache_name))
    return index, {'total': len(los), 'proved': proved, 'rescanned': len(todo)}


def build(zone, base, count, nb=20, workers=8, cache_name=None):
    """全量重建（忽略缓存）。"""
    cache_name = cache_name or ('block_index_%s.json' % zone)
    index = {}
    los = [base + i * nb for i in range(count)]
    log('全量扫描 %d 个区间（%s base=%d）' % (len(los), zone, base))
    t0 = time.time()

    def q(b0):
        return b0, search_block(b0, nb)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for b0, nodes in ex.map(q, los):
            index[str(b0)] = [{'tid': t, 'name': n, 'status': s, 'hi': hi}
                             for t, n, s, lo, hi in nodes]
    save(index, cache_name)
    proved = sum(1 for b0 in los if _is_proved(index.get(str(b0))))
    log('用时 %.0fs：%d/%d 区间已证' % (time.time() - t0, proved, len(los)))
    return index, {'total': len(los), 'proved': proved}


def is_plain_name(name):
    """无后缀节点名（..._k0788）；b 变体是 ..._k0788b。"""
    return bool(re.search(r'_k\d+$', name or ''))


def preferred_node(index, b0, nb=20):
    """同一区间的平行节点里挑「该用」的那个。

    规则（2026-12-24 用户要求：有无 b 节点优先吸收或证明）：
      1) 区间上已有 Proved 的平行节点 -> 用它（吸收，不必再证一遍）；
      2) 否则优先用**无后缀**的节点（k0788 而不是 k0788b）——已经有的节点不用重建；
      3) 都没有返回 None（调用方沿用原来挂着的节点）。

    返回索引里的一条 {name, tid, status}。
    """
    lst = index.get(str(b0)) or []
    if not lst:
        return None
    proved = [x for x in lst if x.get('status') == 'Proved']
    if proved:
        proved.sort(key=lambda x: (0 if is_plain_name(x.get('name')) else 1,
                                   x.get('name') or ''))
        return proved[0]
    plains = [x for x in lst if is_plain_name(x.get('name'))]
    if plains:
        plains.sort(key=lambda x: x.get('name') or '')
        return plains[0]
    return None


def swap_variant(name, newname):
    """换节点名但保留命名空间前缀（Richstein2001.）。

    索引里的名字来自检索结果（没有命名空间），平台全名带命名空间；
    sketch 里 import 用的是去点后的模块名，前缀不一致会 import 到不存在的模块。
    """
    name = name or ''
    newname = newname or ''
    if newname and '.' not in newname and '.' in name:
        return name.split('.', 1)[0] + '.' + newname
    return newname or name


def covered_by_proved(index, b0, nb=20):
    """区间 [b0, b0+nb) 是否已有 Proved 节点。返回 (bool, 节点名)。

    节点名与 preferred_node 的选择保持一致（Proved 里优先无后缀的），
    否则「吸收谁」和「证谁」会各挑各的。
    """
    p = preferred_node(index, b0, nb)
    if p and p.get('status') == 'Proved':
        return True, p.get('name')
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
    ap.add_argument('--full', action='store_true', help='忽略缓存全量重扫')
    a = ap.parse_args()
    if a.cache_only:
        idx = load(a.out)
    elif a.full:
        idx, st = build(a.zone, a.base, a.count, a.nb, a.workers, a.out)
        print(json.dumps(st))
    else:
        idx, st = refresh(a.zone, a.base, a.count, a.nb, a.workers, a.out)
        print(json.dumps(st))
    for i in range(0, len(a.check), 2):
        lo, hi = int(a.check[i]), int(a.check[i + 1])
        ok, nm = covered_by_proved(idx, lo, hi - lo + 1)
        print('  [%d,%d) covered=%s %s' % (lo, hi, ok, nm or ''))