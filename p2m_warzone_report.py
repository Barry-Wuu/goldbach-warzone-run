#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""战区进度报告：chunk / link / 父节点三个层次的 Proved 统计。

用法:
    python p2m_warzone_report.py --grp grp12 --part part_4 --plan chunk_plan_grp12.json
"""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--plan', default='')
    ap.add_argument('--parent-tid', default='')
    a = ap.parse_args()

    plan = {}
    if a.plan:
        pp = os.path.join(WD, a.plan)
        if os.path.exists(pp):
            plan = json.load(open(pp, encoding='utf-8'))

    def status(tid):
        try:
            return g('/theorems/' + tid).get('status')
        except Exception:
            return 'ERR'

    out = []
    out.append('=== %s %s ===' % (a.grp, a.part))
    # chunk 层
    if plan:
        tids = [v['tid'] for v in plan.values()]
        with ThreadPoolExecutor(max_workers=16) as ex:
            sts = list(ex.map(status, tids))
        import collections
        c = collections.Counter(sts)
        out.append('chunk 节点 %d 个：%s' % (len(tids), dict(c)))
        # 按 link 汇总
        bylink = {}
        for k, v in plan.items():
            bylink.setdefault(v.get('link', '?'), []).append(k)
        done_links = []
        for link in sorted(bylink):
            ks = bylink[link]
            ss = [s for k, s in zip([k for k in plan if plan[k].get('link') == link], sts)] \
                if False else None
        # 逐 link 统计（直接按 key 对应顺序取状态）
        idx = {k: s for k, s in zip(plan.keys(), sts)}
        for link in sorted(bylink):
            n = sum(1 for k in bylink[link] if idx.get(k) == 'Proved')
            out.append('  link %s: %d/%d chunk 已证' % (link, n, len(bylink[link])))
    # link 层
    pat = re.compile(r'range_1_' + a.part + r'_' + a.grp + r'_s(\d+)$')
    tot = a.g('/theorems?q=%s&limit=200&offset=0&view=compact' % a.grp).get('total') or 0

    def page(off):
        return g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (a.grp, off))
    links = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, range(0, tot, 200)):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    links[int(m.group(1))] = t.get('status')
    if links:
        import collections
        c = collections.Counter(links.values())
        out.append('link 节点 %d 个：%s' % (len(links), dict(c)))
        op = sorted(s for s, st in links.items() if st != 'Proved')
        if op:
            out.append('  未 Proved 的 link：%s' % op)
    # 父节点
    if a.parent_tid:
        d = g('/theorems/' + a.parent_tid)
        out.append('父节点 %s status=%s' % (a.parent_tid, d.get('status')))
    txt = '\n'.join(out)
    print(txt)
    try:
        with open(os.environ.get('GITHUB_STEP_SUMMARY', '/dev/null'), 'a') as f:
            f.write('```\n' + txt + '\n```\n')
    except Exception:
        pass


if __name__ == '__main__':
    main()
