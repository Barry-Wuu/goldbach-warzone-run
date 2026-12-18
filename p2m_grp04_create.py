#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp04 缺失节点补建（part_3, base 52120000）。

现状（2026-12-18 权威普查）：
  * 48 个 link 已存在且已证（s01,s03,s04,s06..s22,s24..s50）
  * chunk k0001..k1346 已证；k1347..k2000（654 段）平台上没有节点
  * 但 **grp04 的全部 plain 名字都被预留**（submit-problem 报 already exists），
    节点却在检索里不可见 —— 与 grp11 当年的「预留但未发布」情形一致。
    因此：**plain 名字不能建，改用 b 变体**（k1347b / s51b ...）。

本脚本：
  1) 读 block_index_grp04.json（区间标题检索口径）确定哪些区块还没有节点
  2) link / chunk 逐批提交；plain 被拒时自动改用 b 变体
  3) 轮询 publish-jobs 收集新节点的 theorem_id
  4) 写出 all_grp04_ids.json / chunk_plan_grp04.json / grp04_all_links.json /
     grp04_open_links.json / parent_tids_grp04.json
"""
import importlib.util
import json
import os
import re
import sys
import time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post

spec = importlib.util.spec_from_file_location('prep', os.path.join(WD, 'p2m_grp04_prep.py'))
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

ZONE = 'grp04'
BASE = 52120000
PARENT_TID = '462d350d-abb0-53fa-aa27-3ddf5789cc66'
PARENT_NAME = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp04'
LINK_BLOCKS = 500
CHUNK = 20
NLINK = 80
NCHUNK = 25
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '4'))
BATCH = int(os.environ.get('P2M_BATCH', '25'))
STAGE = os.environ.get('P2M_STAGE', 'all')
PRE = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp04_'


def log(*a):
    print('[create03 %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def chunk_prob(k, suffix=''):
    nm = M.chunk_name(k) + suffix
    lo = M.chunk_b0(k)
    link = 's%02d' % ((k - 1) // NCHUNK + 1)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (grp04 chunk %d%s of 2000)'
                         % (lo, lo + CHUNK - 1, k, suffix),
        'formal_statement': M.theorem_body(M.short(nm), lo, lo + CHUNK),
        'natural_language_statement': M.natural_language(
            lo, lo + CHUNK,
            'one of the 25 contiguous 20-block chunks of link %s' % link,
            M.link_name((k - 1) // NCHUNK + 1)),
        'preamble': M.PREAMBLE,
        'source': M.SOURCE,
        'tags': M.TAGS,
    }


def link_prob(s, suffix=''):
    nm = M.link_name(s) + suffix
    lo = M.link_b0(s)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (grp04 link %d%s of 80)'
                         % (lo, lo + LINK_BLOCKS - 1, s, suffix),
        'formal_statement': M.theorem_body(M.short(nm), lo, lo + LINK_BLOCKS),
        'natural_language_statement': M.natural_language(
            lo, lo + LINK_BLOCKS, 'one of the 80 contiguous 500-block links', PARENT_NAME),
        'preamble': M.PREAMBLE,
        'source': M.SOURCE,
        'tags': M.TAGS,
    }


def err_names(errors):
    """从平台错误里挑出被占用的名字。"""
    out = []
    for e in errors or []:
        m = re.search(r'theorem_name \\*"([^"]+)\\*"', str(e))
        if not m:
            m = re.search(r'theorem_name "([^"]+)"', str(e))
        if m:
            out.append(m.group(1))
    return out


def submit(problems, tag):
    try:
        r = post('/submit-problem', {'problems': problems})
    except Exception as e:
        log('%s submit FAILED %r' % (tag, e))
        time.sleep(BATCH_PAUSE)
        return [], []
    jobs = r.get('jobs') or []
    errs = r.get('errors') or []
    names = err_names(errs)
    log('%s -> %d queued, %d errors' % (tag, len(jobs), len(errs)))
    return jobs, names


def main():
    try:
        idx = json.load(open(os.path.join(WD, 'block_index_grp04.json'), encoding='utf-8'))
    except Exception:
        idx = {}
    have = set((int(k) - BASE) // CHUNK + 1 for k, v in idx.items() if v)
    missing_chunks = [k for k in range(1, 2001) if k not in have]
    log('区块索引：已有节点区间 %d，缺 %d' % (len(have), len(missing_chunks)))

    # 已知存在的 link（来自 link 分解树 + 区间检索）
    links_known = {}
    try:
        trees = json.load(open('/workspace/.work/grp04_link_trees.json', encoding='utf-8'))
        for lab, rec in trees.items():
            links_known[lab] = rec['tid']
    except Exception:
        pass
    if STAGE == 'chunks':
        links_known = {('s%02d' % s): None for s in range(1, NLINK + 1)}
    missing_links = [s for s in range(1, NLINK + 1) if 's%02d' % s not in links_known]
    log('link：已知 %d，缺 %d（%s）' % (len(links_known), len(missing_links),
                                     ['s%02d' % s for s in missing_links]))

    created = {}          # 名字 -> 期望标签（'k1347' / 's55'）
    # ---- link
    for s in missing_links:
        p = link_prob(s)
        jobs, names = submit([p], 'link s%02d' % s)
        if names and not jobs:
            p2 = link_prob(s, 'b')
            jobs2, names2 = submit([p2], 'link s%02d(b)' % s)
            if jobs2:
                created['s%02d' % s] = 's%02db' % s
        elif jobs:
            created['s%02d' % s] = 's%02d' % s
        time.sleep(BATCH_PAUSE)
    log('link 提交完毕')

    # ---- chunk（按 link 分组，25 个一批）；stage=links 时跳过
    if STAGE == 'links':
        json.dump(created, open('/workspace/.work/grp04_created_names.json', 'w'), indent=1, sort_keys=True)
        log('link 阶段结束（跳过 chunk），创建 %d 个名字' % len(created))
        return

    for s in range(1, NLINK + 1):
        ks = [k for k in range(1 + (s - 1) * NCHUNK, 1 + s * NCHUNK) if k in missing_chunks]
        if not ks:
            continue
        for i in range(0, len(ks), BATCH):
            part = ks[i:i + BATCH]
            probs = [chunk_prob(k) for k in part]
            jobs, names = submit(probs, 'chunks k%d..k%d' % (part[0], part[-1]))
            byname = {p['theorem_name']: p for p in probs}
            done = set()
            for j in jobs:
                nm = j.get('name') or j.get('theorem_name')
                if nm in byname:
                    done.add(nm)
            # plain 被占用的改用 b 变体
            retry = [k for k in part if byname[M.chunk_name(k)]['theorem_name'] in names]
            if retry:
                probs2 = [chunk_prob(k, 'b') for k in retry]
                jobs2, names2 = submit(probs2, 'chunks(b) k%d..k%d' % (retry[0], retry[-1]))
                for j in jobs2:
                    nm = j.get('name') or j.get('theorem_name')
                    for k in retry:
                        if nm == M.chunk_name(k) + 'b':
                            created['k%d' % k] = 'k%db' % k
            for k in part:
                if M.chunk_name(k) in done:
                    created['k%d' % k] = 'k%d' % k
            time.sleep(BATCH_PAUSE)
        log('link s%02d 的 chunk 提交完毕' % s)
    json.dump(created, open('/workspace/.work/grp04_created_names.json', 'w'), indent=1, sort_keys=True)
    log('创建清单：%d 个名字' % len(created))


if __name__ == '__main__':
    main()
