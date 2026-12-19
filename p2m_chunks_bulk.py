#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量建某战区的 chunk 节点（b 变体优先），只提交、不做检索。

为什么不用 p2m_grp05_prep.py 的 chunks 阶段：
  那个阶段每建完一批都要靠 find_tid 检索回收 tid，而平台检索索引**有延迟**
  （节点刚建出来时查不到，实测要等 1~3 分钟），于是每个 chunk 要多花
  十几秒到几分钟。2000 个 chunk 累计要多花好几个小时。

这里的做法：
  * 直接用 b 变体名提交（plain 名在 grp08 是**预留名**，平台会拒绝）
  * 只提交，不检索；tid 交给 p2m_zone_registry.py 从 publish-jobs 回收
    （publish-jobs 是权威的「我建了什么」来源，不受检索索引延迟影响）
  * 提交失败的（已存在）直接跳过，幂等

用法:
  python p2m_chunks_bulk.py --zone grp08 --base 52280000 --parent-tid <tid> \
      [--start 1] [--end 2000] [--batch 25]
"""
import argparse
import json
import os
import re
import sys
import time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import post

CHUNK = 20


def log(*a):
    print('[bulk %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zone', required=True)
    ap.add_argument('--part', default='part_3')
    ap.add_argument('--base', type=int, required=True)
    ap.add_argument('--parent-tid', default='')
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=2000)
    ap.add_argument('--batch', type=int, default=25)
    ap.add_argument('--pause', type=float, default=2.0)
    a = ap.parse_args()

    PRE = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (a.part, a.zone)

    # 与 p2m_grp05_prep.py 的 theorem_body / natural_language 完全一致
    sys.path.insert(0, WD)
    os.environ.setdefault('P2M_GRP', a.zone)
    os.environ.setdefault('P2M_GRPBASE', str(a.base))
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'prep_' + a.zone, os.path.join(WD, 'p2m_grp05_prep.py'))
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)
    assert prep.GRP == a.zone and prep.BASE == a.base, 'prep 参数与命令行不一致'
    assert prep.PREFIX == PRE, 'prep PREFIX 与命令行不一致'

    made, skipped = [], []
    ks = list(range(a.start, a.end + 1))
    for i in range(0, len(ks), a.batch):
        part = ks[i:i + a.batch]
        probs = [prep.chunk_prob(k, 'b') for k in part]
        try:
            r = post('/submit-problem', {'problems': probs})
        except Exception as e:
            log('batch %d..%d submit FAILED %r' % (part[0], part[-1], e))
            time.sleep(10)
            continue
        jobs = r.get('jobs') or []
        errs = r.get('errors') or []
        ok = 0
        for j in jobs:
            nm = j.get('name') or j.get('theorem_name') or ''
            if nm:
                made.append(nm)
                ok += 1
        for e in errs:
            m = re.search(r'theorem_name \*"([^"]+)\*"', str(e))
            if not m:
                m = re.search(r'theorem_name "([^"]+)"', str(e))
            if m and 'already exists' in str(e):
                skipped.append(m.group(1))
        if (i // a.batch) % 10 == 0:
            log('%d/%d  建 %d，已存在 %d'
                % (part[-1] - a.start + 1, len(ks), len(made), len(skipped)))
        time.sleep(a.pause)

    out = os.path.join(WD, 'bulk_created_%s.json' % a.zone)
    json.dump({'made': made, 'skipped': skipped},
              open(out, 'w', encoding='utf-8'), indent=1)
    log('完成：新建 %d，已存在 %d -> %s' % (len(made), len(skipped), out))


if __name__ == '__main__':
    main()
