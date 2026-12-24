#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 range 层父节点归约到它的 part 孩子（6 字头收口用）。

层级：chunk_1_range_2_lower (60000000-64999999) -> part_11..15（每个 1M 块）

与 p2m_fill_grps.py（part -> 25 grp）同构，区别：
  - 孩子是 part 层（每个 1M 块），数量由父区间决定（这里 5 个）；
  - 孩子从 part_queue.json 取（那里有 part 的 tid），不依赖当前分解树 ——
    父节点的分解树此时还没有这些 part（挂树正是这一步做的）。

用法：
    python p2m_fill_range.py --parent-tid <tid>            # 提交归约 sketch
    python p2m_fill_range.py --parent-tid <tid> --dry-run  # 只打印 sketch
    python p2m_fill_range.py --parent-tid <tid> --force    # 已有 sketch 也再投一份
"""
import argparse, json, os, re, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)

import p2m_fill_grps as FG
from p2m_ci_api import g

MILLION = 1000000
BASE_BLOCK = 50000000


def part_block_range(num):
    """part_N 覆盖的块区间 [50M+(N-1)*1M, 50M+N*1M)。"""
    lo = BASE_BLOCK + (num - 1) * MILLION
    return lo, lo + MILLION


def kids_from_queue(parent_lo, parent_hi, queue_file):
    """队列里落在父区间内的 part 孩子：[{name,tid,lo,hi,status}]。"""
    q = json.load(open(queue_file, encoding='utf-8'))
    out = []
    for e in (q.get('order') or []):
        n = int(re.sub(r'\D', '', e.get('part') or '') or 0)
        if not n or not e.get('tid'):
            continue
        lo, hi = part_block_range(n)
        if lo < parent_lo or hi > parent_hi:
            continue
        t = g('/theorems/' + e['tid']) or {}
        out.append({'name': t.get('theorem_name'), 'tid': e['tid'], 'lo': lo, 'hi': hi,
                    'status': t.get('status')})
    out.sort(key=lambda x: x['lo'])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parent-tid', required=True)
    ap.add_argument('--queue', default=os.path.join(WD, 'part_queue.json'))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()

    m = FG.meta(a.parent_tid)
    name, lo, hi, status = m['name'], m['lo'], m['hi'], m['status']
    print('[fill-range] 父节点 %s [%s,%s) status=%s' % (name, lo, hi, status))
    if lo is None:
        print('[fill-range] 父节点区间解析失败')
        return 1
    kids = kids_from_queue(lo, hi, a.queue)
    print('[fill-range] part 孩子 %d 个：' % len(kids))
    for k in kids:
        print('   %-58s [%d,%d) %s' % ((k['name'] or '').split('.')[-1], k['lo'], k['hi'], k['status']))
    if not kids:
        print('[fill-range] 队列里没有落在该区间的 part')
        return 1
    cur = lo
    for k in kids:
        if k['lo'] != cur:
            print('[fill-range] !! 区间不连续：期望 %d 实得 %d（%s）' % (cur, k['lo'], k['name']))
            return 1
        cur = k['hi']
    if cur != hi:
        print('[fill-range] !! 未覆盖到父区间末端：%d != %d' % (cur, hi))
        return 1
    kidmap = {i + 1: (k['name'], k['tid'], k['lo']) for i, k in enumerate(kids)}
    if a.dry_run:
        sol = FG.make_sketch(name, lo, hi, kidmap)
        print('[fill-range] --dry-run，sketch %d 字符：' % len(sol))
        print(sol)
        return 0
    st = FG.submit_sketch(a.parent_tid, name, lo, hi, kidmap, dry=False, force=a.force)
    print('[fill-range] sketch 结果:', st)
    time.sleep(2)
    got = [c.get('theorem_name') for c in FG.children(a.parent_tid)]
    print('[fill-range] 挂树后孩子 %d 个：%s' % (len(got), [n.split('.')[-1] for n in got]))
    return 0


if __name__ == '__main__':
    sys.exit(main())