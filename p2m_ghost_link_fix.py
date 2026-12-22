#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""处理「幽灵预留名」的 link：官方名报 already exists 但节点不存在时，
建一个 <s>b 变体名（仓库先例：grp11_s01b / s03b / s04b），并把 plan 里该 link 的
chunk 指向变体名。

用法:
    python p2m_ghost_link_fix.py --grp grp25 --part part_5 --link s72 \\
        --base 54960000 --plan chunk_plan_grp25_p5.json
"""
import argparse, json, os, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_bootstrap_link_chunks as B


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--link', required=True, help='如 s72')
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--plan', required=True)
    ap.add_argument('--suffix', default='b', help='变体名后缀')
    a = ap.parse_args()

    s = int(a.link[1:])
    suf = a.link + a.suffix
    lo = a.base + (s - 1) * B.LINK_BLOCKS
    prefix = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s' % (a.part, a.grp)
    nm = prefix + '_' + suf
    short = nm.split('.', 1)[1]

    tid = B.find_existing(a.grp, a.part, s, suffix=suf)
    if not tid:
        tid = B.submit_one(nm, short, lo, lo + B.LINK_BLOCKS,
                           'Segmented sieve witnesses, blocks %d-%d (%s link %d of 80, variant %s)'
                           % (lo, lo + B.LINK_BLOCKS - 1, a.grp, s, a.link))
        if tid == 'ALREADY':
            tid = None
            for _ in range(18):
                tid = B.find_existing(a.grp, a.part, s, suffix=suf)
                if tid:
                    break
                time.sleep(5)
    print('变体 link %s -> tid=%s (%s..%s)' % (suf, tid, lo, lo + B.LINK_BLOCKS))
    if not tid:
        raise SystemExit('变体 link 也没建成')

    pp = os.path.join(WD, a.plan)
    plan = json.load(open(pp, encoding='utf-8'))
    n = 0
    for k, v in plan.items():
        if k.startswith('__'):
            continue
        if v.get('link') == a.link:
            v['link'] = suf
            n += 1
    plan.setdefault('__links__', {})[suf] = tid
    json.dump(plan, open(pp + '.tmp', 'w', encoding='utf-8'), indent=1)
    os.replace(pp + '.tmp', pp)
    print('plan 里 %d 个 chunk 改指向 %s' % (n, suf))


if __name__ == '__main__':
    main()
