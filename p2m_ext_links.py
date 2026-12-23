#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""part_8 吸收别人已设 link 的共享逻辑（p2m_sweep 与 p2m_dispatch 共用）。

背景（2026-12-23 用户要求）：默认仍按 20 link（×100 chunk ×20 块）建我们自己的
结构，但平台上别人已设的 link 要兼容吸收。实测别人（如 80-link ×500 块流水线）会在
同一 grp 下建 78+ 个 500 块区间的 link 且已全部 Proved，这些节点命题形式与我们
完全一致（只 hlo/hhi 数值不同），可直接作为子定理嵌进我们 2000 块 link 的 sketch：

  exact <外部 link 全名> b hb (by omega) hk

这样外部已证区间的 chunk 既不用证也不用派工，而我们 link 仍是干净的 2000 块区间，
父归约连续覆盖不受影响。
"""
import json, os, re, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
TTL = int(os.environ.get('P2M_EXT_SEG_TTL', '1200'))


def _log(*a):
    print('[ext-absorb %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def cache_path(grp, part):
    return os.path.join(WD, 'state', 'ext_proved_%s_%s.json' % (grp, part))


def external_proved_segments(g, grp, part, grpbase, nlink, link_blocks, chunk,
                             parent_tid='', refresh=False):
    """平台上本 grp 区间内已 Proved 的外部 link 段 [(lo, hi, full_name, tid)]（带磁盘缓存）。"""
    cp = cache_path(grp, part)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    if not refresh:
        try:
            if time.time() - os.path.getmtime(cp) < TTL:
                return json.load(open(cp, encoding='utf-8'))
        except Exception:
            pass
    prefix = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (part, grp)
    lo_all, hi_all = grpbase, grpbase + nlink * link_blocks
    nodes = {}
    if parent_tid:
        try:
            d = g('/theorems/%s/decompositions' % parent_tid)
            for dec in (d.get('decompositions') or []):
                if dec.get('deprecated_at'):
                    continue
                for c in (dec.get('children') or []):
                    nm, tid = c.get('theorem_name'), c.get('theorem_id')
                    if nm and tid and nm.startswith(prefix) and re.match(r'^s\d+[a-z]*$', nm[len(prefix):]):
                        nodes[nm] = tid
        except Exception as e:
            _log('tree scan skipped: %r' % (repr(e)[:100],))
    q = '%s_s' % grp
    for off in (0, 100, 200):
        try:
            r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (q, off))
        except Exception:
            break
        items = r.get('theorems') or []
        for t in items:
            nm, tid = t.get('theorem_name'), t.get('theorem_id')
            if nm and tid and nm.startswith(prefix) and re.match(r'^s\d+[a-z]*$', nm[len(prefix):]):
                nodes[nm] = tid
        if len(items) < 100:
            break

    def qone(kv):
        nm, tid = kv
        try:
            d = g('/theorems/' + tid)
            fs = d.get('formal_statement') or ''
            m = re.search(r'hlo\s*:\s*(\d+)\s*<=\s*b.*?hhi\s*:\s*b\s*<\s*(\d+)', fs, re.S)
            if not m or d.get('status') != 'Proved':
                return None
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo < lo_all or hi > hi_all or hi - lo < chunk or (hi - lo) % chunk != 0:
                return None
            return [lo, hi, nm, tid]
        except Exception:
            return None

    out = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for r in ex.map(qone, sorted(nodes.items())):
            if r:
                out.append(r)
    out.sort(key=lambda x: x[0])
    try:
        json.dump(out, open(cp, 'w', encoding='utf-8'))
    except Exception:
        pass
    _log('%s/%s 外部已 Proved link 段: %d 个' % (part, grp, len(out)))
    return out


def merge_external_segments(items, b0, span, ext, chunk=20, exclude_tid=None):
    """把外部已 Proved link 段与我们的 chunk 段合并成连续覆盖 [b0, b0+span) 的段列表。

    返回 (segs, absorbed_k_set)；无法严格连续覆盖时返回 None（调用方回退原逻辑）。
    """
    lo_lim, hi_lim = b0, b0 + span
    cand = sorted([x for x in ext if x[0] >= lo_lim and x[1] <= hi_lim
                   and (x[0] - b0) % chunk == 0 and (x[1] - x[0]) % chunk == 0],
                  key=lambda x: (x[0], -(x[1] - x[0])))
    chosen, last_hi = [], -1
    for x in cand:
        if x[3] == exclude_tid or x[0] < last_hi:
            continue
        chosen.append(x)
        last_hi = x[1]
    if not chosen:
        return list(items), set()
    by_b0 = {}
    for it in items:
        by_b0.setdefault(int(it.get('b0') or 0), it)

    def fill(cur, end):
        segs = []
        while cur < end:
            it = by_b0.get(cur)
            if not it:
                return None
            segs.append(it)
            cur += int(it.get('nb') or chunk)
        return segs if cur == end else None

    segs, cur = [], b0
    for lo, hi, nm, tid in chosen:
        if cur < lo:
            s = fill(cur, lo)
            if s is None:
                return None
            segs.extend(s)
        segs.append({'b0': lo, 'nb': hi - lo, 'name': nm, 'use_name': nm,
                     'k': 'ext_%d' % lo, 'status': 'Proved', 'ext': True})
        cur = hi
    if cur < hi_lim:
        s = fill(cur, hi_lim)
        if s is None:
            return None
        segs.extend(s)
    pos = b0
    for it in segs:
        if int(it['b0']) != pos:
            return None
        pos += int(it.get('nb') or chunk)
    if pos != hi_lim:
        return None
    absorbed = set()
    for it in items:
        b0c, nbc = int(it.get('b0') or 0), int(it.get('nb') or chunk)
        if any(lo <= b0c and b0c + nbc <= hi for lo, hi, _, _ in chosen):
            absorbed.add(it.get('k'))
    return segs, absorbed


def covered_by_external(b0c, nbc, ext):
    """chunk 区间 [b0c, b0c+nbc) 是否被某个外部已 Proved 段完整覆盖。"""
    for lo, hi, _, _ in ext:
        if lo <= b0c and b0c + nbc <= hi:
            return True
        if lo > b0c:
            break
    return False
