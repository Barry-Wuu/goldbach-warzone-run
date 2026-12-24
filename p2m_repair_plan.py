#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用**权威分页扫描**修复 chunk plan：把平台上已存在但 plan 里缺的节点补进去。

为什么需要：
    平台检索索引（/theorems?q=）会滞后几分钟，而 zone 计划与我们的 bootstrap
    会并发发布同名 chunk —— submit 报 already exists，但按名字回查 90s 还是查不到，
    于是这些节点被误判成「建不出来」而漏在 plan 之外（它们的证书就没法证）。
    /theorems?q= + offset 分页是权威来源（不受索引/分词影响），扫一遍即可对齐。

用法:
    python p2m_repair_plan.py --grp grp25 --part part_5 --base 54960000 \\
        --plan chunk_plan_grp25_p5.json
"""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
from p2m_ci_api import g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--plan', required=True)
    ap.add_argument('--nlink', type=int, default=80)
    ap.add_argument('--kbase', type=int, default=1)
    ap.add_argument('--alt-kbase', type=int, default=20000)
    a = ap.parse_args()

    pat = re.compile(re.escape(ZSEG.seg_for_part(a.part)) + '_' + a.part + '_' + a.grp + r'_k(\d+)$')

    def page(off):
        return g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (a.grp, off))

    tot = g('/theorems?q=%s&limit=200&offset=0&view=compact' % a.grp).get('total') or 0
    found = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, range(0, tot, 200)):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    found[int(m.group(1))] = (t.get('theorem_id'), t.get('status'),
                                              t.get('theorem_title') or '')
    print('平台上有 %d 个 %s %s chunk 节点' % (len(found), a.part, a.grp))

    pp = os.path.join(WD, a.plan)
    plan = json.load(open(pp, encoding='utf-8'))
    added = 0
    missing = []
    for s in range(1, a.nlink + 1):
        for j in range(25):
            b0 = a.base + (s - 1) * 500 + j * 20
            # 先看 plan 里有没有（按 b0 找，避免重复）
            hit = None
            for kk, vv in plan.items():
                if kk.startswith('__'):
                    continue
                if vv.get('b0') == b0:
                    hit = kk
                    break
            if hit:
                continue
            k = a.kbase + (s - 1) * 25 + j
            rec = found.get(k)
            if not rec:
                rec = found.get(a.alt_kbase + (s - 1) * 25 + j)
                if rec:
                    k = a.alt_kbase + (s - 1) * 25 + j
            if not rec:
                missing.append((s, j, b0))
                continue
            tid, st, title = rec
            key = '%s_%s_k%04d' % (a.grp, a.part.replace('part_', 'p'), k)
            plan[key] = {'tid': tid, 'b0': b0, 'link': 's%02d' % s,
                         'grp': a.grp, 'part': a.part}
            added += 1
    json.dump(plan, open(pp + '.tmp', 'w', encoding='utf-8'), indent=1)
    os.replace(pp + '.tmp', pp)
    print('补进 plan %d 条；plan 现共 %d 条' % (added, len([k for k in plan if not k.startswith('__')])))
    if missing:
        print('仍然缺失 %d 个（需要 bootstrap 用备用 k 段补建）: %s' % (len(missing), missing[:10]))
    else:
        print('全部齐了')


if __name__ == '__main__':
    main()
