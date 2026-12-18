#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp03 战区名册生成：把所有 chunk / link 节点的 tid 落盘，供 CI 使用。

数据来源（都是权威口径，不用检索猜）：
  * link 分解树    -> 已证 chunk k0001..k1250 的 tid
  * 区块级索引    -> 已证 chunk k1251..k1346 的 tid（不在任何 link 树下）
  * publish-jobs  -> 本轮新建的 b 变体节点（k1347b.. / s02b..）的 tid

输出：
  all_grp03_ids.json     {chunk_key: tid}
  chunk_plan_grp03.json  {plan_key: {tid, b0, link, name}}
  grp03_all_links.json   {sNN: tid}
  grp03_open_links.json  {sNN: tid}          仅未证 link
  grp03_link_nodes.json  {sNN: {name, tid, status}}   父归约兜底用
  parent_tids_grp03.json {grp03: parent_tid}
"""
import json
import os
import re
import sys
import time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

ZONE = 'grp03'
BASE = 52080000
PARENT_TID = '5c2dee28-e9e4-5bb8-9e56-02fa764316bb'
PRE = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_'
CHUNK = 20
NCHUNK = 25
NLINK = 80


def log(*a):
    print('[reg03 %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def poll_publish(wanted, rounds=None, pause=20):
    rounds = rounds if rounds is not None else int(os.environ.get('P2M_POLL_ROUNDS', '40'))
    """wanted: {name: label}。轮询 publish-jobs 拿 theorem_id。"""
    got = {}
    for r in range(rounds):
        if not wanted:
            break
        for off in range(0, 1200, 100):
            try:
                j = g('/publish-jobs?kind=problem&limit=100&offset=%d' % off)
            except Exception:
                continue
            js = j.get('publish_jobs') or []
            for x in js:
                nm = x.get('theorem_name') or ''
                if nm in wanted and x.get('theorem_id'):
                    got[nm] = x['theorem_id']
            if len(js) < 100:
                break
        log('第 %d 轮：已发布 %d/%d' % (r + 1, len(got), len(wanted)))
        if len(got) >= len(wanted):
            break
        time.sleep(pause)
    return got


def main():
    ids = {}
    links = {}

    # 1) link 分解树：chunk k0001..k1250 + 48 个已证 link
    try:
        trees = json.load(open('/workspace/.work/grp03_link_trees.json', encoding='utf-8'))
    except Exception:
        trees = {}
    for lab, rec in trees.items():
        links[lab] = {'name': PRE + lab, 'tid': rec['tid'], 'status': rec.get('status', 'Proved')}
        for c in rec.get('children') or []:
            m = re.search(r'_k(\d+)([a-z]?)$', c.get('name') or '')
            if m and c.get('tid'):
                ids[m.group(1) + (m.group(2) or '')] = c['tid']
    log('link 分解树：%d 个 link，%d 个 chunk' % (len(links), len(ids)))

    # 2) 区块级索引：k1251..k1346（已证但不在 link 树下）
    bidx = json.load(open(os.path.join(WD, 'block_index_grp03.json'), encoding='utf-8'))
    for b0, lst in bidx.items():
        for x in lst:
            m = re.search(r'_k(\d+)([a-z]?)$', x.get('name') or '')
            if m and x.get('tid'):
                key = m.group(1) + (m.group(2) or '')
                ids.setdefault(key, x['tid'])
    log('加上区块索引后 chunk：%d' % len(ids))

    # 3) 本轮新建的 b 变体
    wanted = {}
    try:
        created = json.load(open('/workspace/.work/grp03_created_names.json', encoding='utf-8'))
    except Exception:
        created = {}
    for label, suffix in created.items():
        full = PRE + suffix
        wanted[full] = (label, suffix)
    # 直接从 publish-jobs 的最近窗口里捞本战区已发布的节点（补建脚本可能还没写清单）
    for off in range(0, 1200, 100):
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
                sfx = 'b' if suf.endswith('b') else ''
                if m.group(1) == 'k':
                    lab = m.group(2) + sfx
                else:
                    lab = 's%02d' % int(m.group(2)) + sfx
                wanted.setdefault(nm, (lab, suf))
        if len(js) < 100:
            break
    log('待发布的新节点：%d' % len(wanted))
    got = poll_publish(wanted)
    for full, tid in got.items():
        label, suffix = wanted[full]
        m = re.fullmatch(r'([sk])(\d+)([a-z]?)', suffix or '')
        if m and m.group(1) == 's':
            links['s%02d%s' % (int(m.group(2)), m.group(3) or '')] = {
                'name': full, 'tid': tid, 'status': 'Open'}
        elif m:
            # chunk 的 key 是纯数字段（'1641' / '1641b'）
            ids[m.group(2) + (m.group(3) or '')] = tid
    log('发布后：link %d，chunk %d' % (len(links), len(ids)))

    # link 的真实状态要现查（新节点刚建时一律记成 Open，实际可能已被 sketch 证掉）
    from concurrent.futures import ThreadPoolExecutor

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
    log('link 状态：%d/%d 已证' % (nproved, len(links)))

    # 4) 落盘
    plan = {}
    for k, tid in ids.items():
        n = int(k.rstrip('b'))
        plan['%s_k%s' % (ZONE, k)] = {'tid': tid, 'b0': BASE + (n - 1) * CHUNK,
                                       'link': 's%02d' % ((n - 1) // NCHUNK + 1),
                                       'name': PRE + 'k' + k}
    all_links = {lab: rec['tid'] for lab, rec in links.items()}
    open_links = {lab: rec['tid'] for lab, rec in links.items()
                  if rec.get('status') != 'Proved'}
    json.dump(ids, open(os.path.join(WD, 'all_%s_ids.json' % ZONE), 'w'), indent=1, sort_keys=True)
    json.dump(plan, open(os.path.join(WD, 'chunk_plan_%s.json' % ZONE), 'w'), indent=1, sort_keys=True)
    json.dump(all_links, open(os.path.join(WD, '%s_all_links.json' % ZONE), 'w'), indent=1, sort_keys=True)
    json.dump(open_links, open(os.path.join(WD, '%s_open_links.json' % ZONE), 'w'), indent=1, sort_keys=True)
    json.dump(links, open(os.path.join(WD, '%s_link_nodes.json' % ZONE), 'w'), indent=1, sort_keys=True)
    json.dump({ZONE: PARENT_TID}, open(os.path.join(WD, 'parent_tids_%s.json' % ZONE), 'w'), indent=1)
    log('写出：ids=%d plan=%d links=%d open_links=%d' %
        (len(ids), len(plan), len(all_links), len(open_links)))
    missing_link = ['s%02d' % s for s in range(1, NLINK + 1)
                   if not any(k == 's%02d' % s or k == 's%02db' % s for k in links)]
    log('link 仍缺：%s' % (missing_link or '无'))
    idset = set(ids)
    missing_chunk = [k for k in range(1, 2001)
                     if not (('%04d' % k) in idset or ('%04db' % k) in idset or str(k) in idset
                           or (str(k) + 'b') in idset)]
    log('chunk 仍缺 %d 个（例：%s）' % (len(missing_chunk), missing_chunk[:8]))


if __name__ == '__main__':
    main()
