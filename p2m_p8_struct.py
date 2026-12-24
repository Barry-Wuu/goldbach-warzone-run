#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""part_8 每个 grp 的切分结构（link 数 / 每 link chunk 数 / 每 link 块数）——兼容模式。

为什么需要（2026-12-23 grp05 事故）：
  同一个 part_8 grp 可能**已经被别的流水线用另一种切分建过**
  （平台上 grp05~grp08 是 80 link × 25 chunk × 20 块，每 link 500 块；
   我们 part_8 原设计是 20 link × 100 chunk × 2000 块）。
  硬编码 20/100/2000 会连环踩坑：link 同名但区间对不上 -> 复用错节点 ->
  plan 多出条目、link 区间断裂 -> 父归约永远合不拢 -> link 数=0 / todo=0，40 核空转。

兼容模式的优先级：
  1. 结构文件 p8_struct_<grp>.json（bootstrap 探测后写进仓库，最权威）；
  2. 环境变量 P2M_NLINK / P2M_NCHUNK / P2M_LINK_BLOCKS；
  3. 默认 8 link × 250 chunk × 5000 块（见 LINK_COUNT_BUDGET.md 的实测下限）。

  2026-12-23 用户决定：**默认设 8 link**（每 link 250 chunk / 5000 块）。
  下限来自平台对「单个 proof-sketch 的 import 编译」300 秒硬上限的实测：
  每 link 挂 250 个 chunk 编译 130~150 秒（通过），挂 300 个就超时（ERROR:
  Module compilation timed out after 300s）。一个 grp = 40000 块 = 2000 个
  20 块 chunk，所以 2000/250 = 8 个 link 是地板：1~7 个 link 一定超时，
  8 个 link 留约 2 倍余量。实测表见 LINK_COUNT_BUDGET.md。
  别人已设的 link 由 p2m_bootstrap_links_conc.py 按「区间一致即吸收复用
  （已 Proved 优先）」收进我们的槽位中。

另外：已被别人证完的区块由 p2m_block_search 的区块级守卫跳过（不重复证明），
所以兼容模式下我们只补真正缺的那部分。
"""
import json, os, re, sys, urllib.parse

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
NS = 'Richstein2001'
DEFAULT = {'nlink': 8, 'nchunk': 250, 'link_blocks': 5000, 'chunk': 20}


def struct_path(grp, tag=None):
    tag = (tag if tag is not None else os.environ.get('P2M_TAG', '')) or 'p8'
    if tag == 'p8':
        return os.path.join(WD, 'p8_struct_%s.json' % grp)
    return os.path.join(WD, '%s_struct_%s.json' % (tag, grp))


def save_struct(grp, nlink, nchunk, link_blocks, chunk=20, source='detect'):
    d = {'grp': grp, 'nlink': int(nlink), 'nchunk': int(nchunk),
         'link_blocks': int(link_blocks), 'chunk': int(chunk), 'source': source}
    with open(struct_path(grp), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return d


def load_struct(grp):
    try:
        return json.load(open(struct_path(grp), encoding='utf-8'))
    except Exception:
        return None


def _find_link_tid(grp, part, suffix):
    """按**全名**精确找 link 节点（搜索索引会漏，必须全名校验）。"""
    from p2m_ci_api import g
    nm = ZSEG.parent_full(part, grp) + '_' + suffix
    short = nm.split('.', 1)[-1]
    parts = short.split('_')
    for q in ('_'.join(parts[-6:]), '_'.join(parts[-5:]), short):
        try:
            r = g('/theorems?limit=100&q=' + urllib.parse.quote(q))
        except Exception:
            continue
        for t in (r.get('theorems') or []):
            if t.get('theorem_name') == nm and t.get('theorem_id'):
                return t['theorem_id']
    return None


def detect(grp, base, part='part_8', chunk=20, total_blocks=40000,
          probes=('s01', 's02', 's06', 's20', 's21', 's40', 's60')):
    """在平台上找该 grp 已存在的 link，按它自己声明的区间反推切分。"""
    from p2m_ci_api import g
    for suf in probes:
        tid = _find_link_tid(grp, part, suf)
        if not tid:
            continue
        try:
            st = g('/theorems/' + tid).get('formal_statement') or ''
        except Exception:
            continue
        m = re.search(r'\(hlo\s*:\s*(\d+)\s*<=\s*b\).*?\(hhi\s*:\s*b\s*<\s*(\d+)\)', st, re.S)
        if not m:
            continue
        lo, hi = int(m.group(1)), int(m.group(2))
        lb = hi - lo
        if lb <= 0 or lb % chunk:
            continue
        if total_blocks % lb:
            continue
        return {'nlink': total_blocks // lb, 'nchunk': lb // chunk,
                'link_blocks': lb, 'chunk': chunk, 'evidence': 'link %s [%d,%d)' % (suf, lo, hi)}
    return None


def resolve(grp, base, part='part_8', chunk=None, env=None, detect_on_miss=False):
    """返回该 grp 的切分结构 dict。"""
    env = os.environ if env is None else env
    chunk = int(chunk or env.get('P2M_CHUNK') or DEFAULT['chunk'])
    d = load_struct(grp)
    if d and d.get('nlink'):
        return {'nlink': int(d['nlink']), 'nchunk': int(d['nchunk']),
                'link_blocks': int(d['link_blocks']),
                'chunk': int(d.get('chunk') or chunk), 'source': 'file'}
    if env.get('P2M_NLINK') and env.get('P2M_NCHUNK') and env.get('P2M_LINK_BLOCKS'):
        return {'nlink': int(env['P2M_NLINK']), 'nchunk': int(env['P2M_NCHUNK']),
                'link_blocks': int(env['P2M_LINK_BLOCKS']), 'chunk': chunk, 'source': 'env'}
    if detect_on_miss:
        det = detect(grp, base, part=part, chunk=chunk)
        if det:
            det['source'] = 'platform'
            return det
    out = dict(DEFAULT)
    out['chunk'] = chunk
    out['source'] = 'default'
    return out
