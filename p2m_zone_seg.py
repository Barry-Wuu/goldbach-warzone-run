#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""战区命名里的 range 段（range_1 / range_2_lower / range_2_upper …）。

平台区块层级：
    chunk_1 -> chunk_N（每个 50M 块） -> range_N（每个 10M 块） -> part_N（每个 1M 块） -> grpNN

命名里 range 段插在 chunk_1 和 part_N 之间：
    Richstein2001.segmented_sieve_block_witnesses_chunk_1_<seg>_<part>_<grp>

为什么以前写死 range_1：part_1..part_10 都在 range_1（5 字头），写死没暴露问题。
2026-12-25 起要冲 6 字头 60000000-64999999 —— 那段的父节点是
chunk_1_range_2_lower（平台的 range_2 被拆成 lower/upper 两半），
所以 part_11..part_15 的段是 range_2_lower，part_16..20 是 range_2_upper。

段名按 part 号推：
    part_N 覆盖块 [50M + (N-1)*1M, 50M + N*1M)
    range 序号 = 1 + (N-1)//10        （range_1 = 5 字头，range_2 = 6 字头 …）
    range_2 被平台一分为二 -> lower(11..15) / upper(16..20)

环境变量 P2M_SEG 可强制指定（默认按 part 号推）。
"""
import os, re

NS = 'Richstein2001'
SHORT = 'segmented_sieve_block_witnesses_chunk_1'

# 平台把 range_2 拆成 lower / upper 两半
_SPLIT = {}
for _n in range(11, 16):
    _SPLIT[_n] = 'range_2_lower'
for _n in range(16, 21):
    _SPLIT[_n] = 'range_2_upper'


def part_num(part):
    m = re.search(r'(\d+)', str(part or ''))
    return int(m.group(1)) if m else 0


def seg_for_part(part):
    """part_N -> 'range_1' / 'range_2_lower' / 'range_3' …"""
    env = (os.environ.get('P2M_SEG') or '').strip()
    if env:
        return env
    n = part_num(part)
    if not n:
        return 'range_1'
    if n in _SPLIT:
        return _SPLIT[n]
    return 'range_%d' % (1 + (n - 1) // 10)


def parent_short(part, grp):
    """不含命名空间的父（grp）节点短名。"""
    return '%s_%s_%s_%s' % (SHORT, seg_for_part(part), part, grp)


def parent_full(part, grp):
    return NS + '.' + parent_short(part, grp)


def prefix_full(part, grp):
    """link / chunk 节点名前缀（父名 + 下划线）。"""
    return parent_full(part, grp) + '_'
