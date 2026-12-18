#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用战区名册生成：把某战区所有 chunk / link 节点的 tid 落盘，供 CI 使用。

数据来源（都不用检索猜）：
  * link 分解树      -> link 节点下的 chunk tid（已交过 sketch 的 link 才有）
  * 区块级索引      -> 已证但不在任何 link 树下的 chunk tid
  * 本地 link 名册   -> 已建 link 的 tid
  * publish-jobs    -> 本轮新建的 b 变体节点（最近窗口）

输出：all_<zone>_ids.json / chunk_plan_<zone>.json / <zone>_all_links.json /
      <zone>_open_links.json / <zone>_link_nodes.json / parent_tids_<zone>.json

用法:
  python p2m_zone_registry.py --zone grp04 --part part_3 --base 52120000 \
      --parent-tid <tid> [--rounds 2]
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

CHUNK = 20
NCHUNK = 25
NLINK = 80


def log(*a):
    print('[reg %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zone', required=True)
    ap.add_argument('--part', default='part_3')
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--parent-tid', required=True)
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--pause', type=int, default=15)
    ap.add_argument('--created-file', default='')
    a = ap.parse_args()
    Z, BASE = a.zone, a.base
    PRE = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (a.part, Z)
    ids, links = {}, {}

    # 1) link 名册（本地已有：p2m_zone_links.py 产出）
    try:
        links.update(json.load(open(os.path.join(WD, '%s_link_nodes.json' % Z), encoding='utf-8')))
        log('link 名册 %d' % len(links))
    except Exception:
        log('link 名册缺失')
    # link 分解树里的 chunk
    for lab, rec in list(links.items()):
        try:
            r = g('/theorems/%s/decompositions' % rec['tid'])
        except Exception:
            continue
        best = []
        for dec in (r.get('decompositions') or []):
            kk = [c for c in (dec.get('children') or []) if c.get('theorem_name')]
            if len(kk) > len(best):
                best = kk
        for c in best:
            m = re.search(r'_k(\d+)([a-z]?)$', c.get('theorem_name') or '')
            if m and c.get('theorem_id'):
                ids[m.group(1) + (m.group(2) or '')] = c['theorem_id']

    # 2) 区块级索引里的已证 chunk
    try:
        bidx = json.load(open(os.path.join(WD, 'block_index_%s.json' % Z), encoding='utf-8'))
        for b0, lst in bidx.items():
            for x in lst:
                m = re.search(r'_k(\d+)([a-z]?)$', x.get('name') or '')
                if m and x.get('tid'):
                    ids.setdefault(m.group(1) + (m.group(2) or ''), x['tid'])
    except Exception:
        log('区块索引不可用')
    log('chunk tid 已知 %d' % len(ids))

    # 3) publish-jobs 窗口里的本战区节点
    want = {}
    if a.created_file and os.path.exists(a.created_file):
        try:
            for lab, suf in json.load(open(a.created_file, encoding='utf-8')).items():
                want[PRE + suf] = suf
        except Exception:
            pass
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
                    m = re.fullmatch(r'([sk])(\d+)([a-z]?)', suf)
                    if m:
                        want.setdefault(nm, suf)
            if len(js) < 100:
                break
        got = 0
        for nm, suf in want.items():
            if nm in links and links[nm]['tid']:
                continue
        log('轮 %d：候选新节点 %d' % (rnd + 1, len(want)))
        break

    # 4) 用 publish-jobs 直接取 tid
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
                m = re.fullmatch(r'([sk])(\d+)([a-z]?)', suf)
                if not m:
                    continue
                if m.group(1) == 's':
                    key = 's%02d%s' % (int(m.group(2)), m.group(3) or '')
                    links.setdefault(key, {'name': nm, 'tid': x['theorem_id'], 'status': 'Open'})
                else:
                    ids[m.group(2) + (m.group(3) or '')] = x['theorem_id']
        if len(js) < 100:
            break

    # link 真实状态
    def q(lab):
        rec = links.get(lab) or {}
        try:
            st = g('/theorems/%s' % rec.get('tid')).get('status')
        except Exception:
            st = None
        return lab, st

    with ThreadPoolExecutor(max_workers=10) as ex:
        for lab, st in ex.map(q, sorted(links)):
            if st:
                links[lab]['status'] = st
    nproved = sum(1 for v in links.values() if v.get('status') == 'Proved')
    log('link %d（已证 %d）；chunk tid %d' % (len(links), nproved, len(ids)))

    plan = {}
    for k, tid in ids.items():
        n = int(k.rstrip('b'))
        plan['%s_k%s' % (Z, k)] = {'tid': tid, 'b0': BASE + (n - 1) * CHUNK,
                                    'link': 's%02d' % ((n - 1) // NCHUNK + 1),
                                    'name': PRE + 'k' + k}
    json.dump(ids, open(os.path.join(WD, 'all_%s_ids.json' % Z), 'w'), indent=1, sort_keys=True)
    json.dump(plan, open(os.path.join(WD, 'chunk_plan_%s.json' % Z), 'w'), indent=1, sort_keys=True)
    json.dump({k: v['tid'] for k, v in links.items()},
              open(os.path.join(WD, '%s_all_links.json' % Z), 'w'), indent=1, sort_keys=True)
    json.dump({k: v['tid'] for k, v in links.items() if v.get('status') != 'Proved'},
              open(os.path.join(WD, '%s_open_links.json' % Z), 'w'), indent=1, sort_keys=True)
    json.dump(links, open(os.path.join(WD, '%s_link_nodes.json' % Z), 'w'), indent=1, sort_keys=True)
    json.dump({Z: a.parent_tid}, open(os.path.join(WD, 'parent_tids_%s.json' % Z), 'w'), indent=1)
    log('写出：ids=%d plan=%d links=%d' % (len(ids), len(plan), len(links)))


if __name__ == '__main__':
    main()
