#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量补全 chunk_5 / chunk_6 的 20 个百万块战区：各建 25 个 grp + 投 part->25grp 归约 sketch。

与 p2m_fill_grps.py 的差别：
  * 建完 grp 后**逐个确认 25 个子节点已 PUBLISHED**（搜索接口可查到全名），
    再投 sketch —— 否则 import Theorems.Thm_... 会解析不到而 CE。
  * 目标清单固定 20 个 tid（sub_million_tids.json），全程幂等：
    节点已存在 -> "already exists" 直接忽略；sketch 已存在 -> 跳过。

平台风格结论（2026-12-21 实测，见 MCodeTest.style_bridge 试验节点）：
  omega 可以在 Nat.le / <= 与 Nat.lt / < 之间自由互转；
  解法里的 theorem solution 陈述写法与 problem 的 formal_statement 不一致也接受。
  所以统一用普通 (<=) 风格的子节点与 sketch 陈述，两种族都能用。
"""
import json, os, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_fill_grps as F
import p2m_coop

TIDS = json.load(open('/workspace/.work/sub_million_tids.json'))
OUT = '/workspace/.work/fill20_result.json'


def ensure_published(part_full, timeout=600):
    """确认 25 个 grp 节点都已在平台上可查到（publish 完成）。"""
    names = [part_full + '_grp%02d' % i for i in range(1, F.NGRP + 1)]
    deadline = time.time() + timeout
    missing = list(names)
    while missing and time.time() < deadline:
        still = []
        for nm in missing:
            try:
                tid = p2m_coop.find_node(nm.split('.', 1)[-1])
            except Exception:
                tid = None
            if tid is None:
                still.append(nm)
        missing = still
        if missing:
            time.sleep(15)
    if missing:
        F.log('   !! %d grp 未查到: %s' % (len(missing), missing[:3]))
        return False
    F.log('   25 个 grp 均已 PUBLISHED')
    return True


def main():
    res = {}
    if os.path.exists(OUT):
        try:
            res = json.load(open(OUT))
        except Exception:
            res = {}
    for i, tid in enumerate(TIDS):
        F.log('=== [%d/%d] %s ===' % (i + 1, len(TIDS), tid))
        try:
            m = F.meta(tid)
            part_full = m['name']
            F.log('%s [%s,%s) status=%s' % (part_full, m['lo'], m['hi'], m['status']))
            have = F.existing_grps(tid)
            F.log('   已挂 grp %d/25' % len(have))
            if m['status'] != 'Proved':
                if len(have) < F.NGRP:
                    probs = [F.grp_problem(part_full, m['lo'], m['hi'], k)
                             for k in range(1, F.NGRP + 1)]
                    jobs = F.submit_problems(probs, '%s grps' % part_full.split('.')[-1])
                    if jobs:
                        F.wait_jobs(jobs, '%s grps' % part_full.split('.')[-1])
                    time.sleep(F.BATCH_PAUSE)
                ensure_published(part_full)
                kids = {k: (part_full + '_grp%02d' % k, None, m['lo'] + (k - 1) * F.GRP_BLOCKS)
                        for k in range(1, F.NGRP + 1)}
                st = F.submit_sketch(tid, part_full, m['lo'], m['hi'], kids)
                F.log('   sketch -> %s' % st)
            after = F.existing_grps(tid)
            F.log('   after: grps_attached=%d/25' % len(after))
            res[tid] = {'name': part_full, 'attached': len(after), 'status': m['status']}
        except Exception as e:
            F.log('   ERROR %r' % repr(e)[:300])
            res[tid] = {'error': repr(e)[:300]}
        json.dump(res, open(OUT, 'w'), indent=1)
        time.sleep(2)
    F.log('ALL DONE')


if __name__ == '__main__':
    main()
