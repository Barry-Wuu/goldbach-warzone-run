#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用：收集某战区已发布的 link 节点 tid，写成 link 名册（父归约兜底用）。"""
import argparse, json, os, re, sys, time
WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

ap = argparse.ArgumentParser()
ap.add_argument('--zone', required=True)
ap.add_argument('--part', default='part_3')
ap.add_argument('--rounds', type=int, default=10)
ap.add_argument('--pause', type=int, default=15)
a = ap.parse_args()
PRE = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (a.part, a.zone)
want = {}
for rnd in range(a.rounds):
    for off in range(0, 1600, 100):
        try:
            j = g('/publish-jobs?kind=problem&limit=100&offset=%d' % off)
        except Exception:
            continue
        js = j.get('publish_jobs') or []
        for x in js:
            nm = x.get('theorem_name') or ''
            if nm.startswith(PRE) and x.get('theorem_id'):
                suf = nm[len(PRE):]
                m = re.fullmatch(r's(\d+)([a-z]?)', suf)
                if m:
                    want['s%02d%s' % (int(m.group(1)), m.group(2) or '')] = {
                        'name': nm, 'tid': x['theorem_id'], 'status': 'Open'}
        if len(js) < 100:
            break
    print('[links %s] 轮 %d：已发布 link %d' % (a.zone, rnd + 1, len(want)), flush=True)
    if len(want) >= 80:
        break
    time.sleep(a.pause)

from concurrent.futures import ThreadPoolExecutor


def q(lab):
    rec = want.get(lab) or {}
    try:
        st = g('/theorems/%s' % rec.get('tid')).get('status')
    except Exception:
        st = None
    return lab, st


with ThreadPoolExecutor(max_workers=10) as ex:
    for lab, st in ex.map(q, sorted(want)):
        if st:
            want[lab]['status'] = st
json.dump(want, open(os.path.join(WD, '%s_link_nodes.json' % a.zone), 'w'), indent=1, sort_keys=True)
json.dump({k: v['tid'] for k, v in want.items()},
          open(os.path.join(WD, '%s_all_links.json' % a.zone), 'w'), indent=1, sort_keys=True)
missing = [i for i in range(1, 81)
           if not any(k == 's%02d' % i or k == 's%02db' % i for k in want)]
print('link %d，缺 %s' % (len(want), missing))
