#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地给 link 补归约 sketch：chunk 证满 25 个时，把 link 的归约交上去。

直接复用 p2m_sweep.sketch_missing（与 CI 同一套生成逻辑），
但**不跑** p2m_sweep 的区块索引刷新（那步要 3 分钟，且 CI 已经在跑）。

用法：
  python p2m_local_sketch.py --zone grp04 --base 52120000 \
      --links grp04_open_links.json --ids all_grp04_ids.json
"""
import argparse, json, os, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)

ap = argparse.ArgumentParser()
ap.add_argument('--zone', required=True)
ap.add_argument('--part', default='part_3')
ap.add_argument('--base', type=int, required=True)
ap.add_argument('--links', required=True)
ap.add_argument('--ids', required=True)
ap.add_argument('--block-index', default='')
a = ap.parse_args()

os.environ['P2M_GRP'] = a.zone
os.environ['P2M_PART'] = a.part
os.environ['P2M_GRPBASE'] = str(a.base)
os.environ['P2M_IDS_FILE'] = a.ids
os.environ['P2M_BLOCK_INDEX'] = a.block_index or ('block_index_%s.json' % a.zone)
os.environ.setdefault('P2M_PROVED_CACHE', 'proved_cache_%s.json' % a.zone)

import p2m_sweep as S

links = json.load(open(os.path.join(WD, a.links), encoding='utf-8'))
ids = json.load(open(os.path.join(WD, a.ids), encoding='utf-8'))
print('[sketch %s] link %d，ids %d' % (a.zone, len(links), len(ids)), flush=True)
done = S.sketch_missing(links, ids)
ok = sum(1 for v in done.values() if v == 'submitted')
print('[sketch %s] 提交 %d 个，结果 %s' % (a.zone, ok, done), flush=True)