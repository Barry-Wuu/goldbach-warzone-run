#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp03 战区备料（part_3, blocks 52080000-52119999）。

背景（2026-12-18 普查）：
  * part_3_grp03 的父节点 `5c2dee28-e9e4-5bb8-9e56-02fa764316bb` 存在且 Open，
    但**它的分解树里只有定义根** —— link 层（s01..s80）一个都没有建，
    chunk 层（k0001..k2000）更是全无。
  * 区间标题检索（唯一可靠的判真口径）扫描 52080000-52119999 全域，
    落在这个区间的节点**只有父节点自己**。也就是说 grp03 战区从零开始，
    没有别人已证的部分可以直接引用（part_2_grp03 的 51400000-51439999 是另一段区块，
    命题的 hlo/hhi 不同，不能顶替）。
  * 因此本脚本要干三件事：
      1) 建 80 个 link 节点（s01..s80，每个 500 块）
      2) 建 2000 个 chunk 节点（k0001..k2000，每个 20 块）
      3) 写出 all_grp03_ids.json / chunk_plan_grp03.json 供 CI 用

幂等：已存在的节点只登记，不重复创建。区间标题检索判真 —— 同一段区块
即使有平行节点（别的会话建的），只要已被证过就跳过。

用法：
  python p2m_grp03_prep.py --dry-run    # 只看现状
  python p2m_grp03_prep.py --stage links   # 只建 link
  python p2m_grp03_prep.py --stage chunks  # 只建 chunk
  python p2m_grp03_prep.py --stage all     # 都建（默认）
"""
import argparse
import json
import os
import re
import sys
import time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)

from p2m_ci_api import g, post

GRP = 'grp03'
PART = 'part_3'
GRPBASE = 52080000
LINK_BLOCKS = 500
CHUNK = 20
NLINK = 80
NCHUNK = 25
TOTAL_CHUNK = NLINK * NCHUNK          # 2000
PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (PART, GRP)
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '4'))
RETRY_BACKOFF = float(os.environ.get('P2M_RETRY_BACKOFF', '20'))
IDS = os.path.join(WD, 'all_grp03_ids.json')
PLAN = os.path.join(WD, 'chunk_plan_grp03.json')
LINKS = os.path.join(WD, 'grp03_all_links.json')
OPEN_LINKS = os.path.join(WD, 'grp03_open_links.json')
PARENTS = os.path.join(WD, 'parent_tids_grp03.json')


def log(*a):
    print('[prep11 %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def link_name(s):
    return PREFIX + 's%02d' % s


def chunk_name(k):
    return PREFIX + 'k%04d' % k


def link_b0(s):
    return GRPBASE + (s - 1) * LINK_BLOCKS


def chunk_b0(k):
    return GRPBASE + (k - 1) * CHUNK


def short(name):
    return name.split('.')[-1]


def theorem_body(shortname, lo, hi):
    return ("""namespace Richstein2001
theorem %s (b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q := by sorry
end Richstein2001""" % (shortname, lo, hi))


def natural_language(lo, hi, role, parent_ref):
    return ("For every block index $b$ with\n\n$$\n%d\\le b<%d,\n$$\n\n"
            "every even integer $n$ with $\\max(4,10^6 b)\\le n\\le "
            "\\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, "
            "$2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to "
            "$2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)$] "
            "(\\x60GoldbachSieve.survivors\\x60).\n\n"
            "Role: %s of \\x60%s\\x60 "
            "(blocks %d-%d); the block indices %d-%d are proved together in "
            "one file, as self-contained coverage walks, one per block, each cut at the "
            "block boundary.\n\n"
            "Key steps: every prime \\x60q\\x60 used by the walk is certified by Pocklington's "
            "criterion, packaged as a Pocklington record $(a, R, f_i^{e_i})$ with the order "
            "condition $a^{F/f}\\not\\equiv 1 \\pmod q$; the frame \\x60RSFrame\\x60 re-derives "
            "primality of \\x60q\\x60 from the record alone, so no external primality table is "
            "trusted. The walk maintains an invariant: every even integer below the current "
            "position is already a sum $p + q$ with $p$ a prime $\\le 5569$, and the bitmask $M$"
            "records which of the next even positions are covered. A step of length $d$ moves the "
            "position to $q + 3$ with $q = \\mathrm{pos} + d - 3$, requires the even positions in "
            "the step to be covered already, and then adds the translate $q + p$ for every prime "
            "$p \\le 5569$, i.e. the fixed mask \\x60SPM3\\x60."
            % (lo, hi, role, parent_ref, GRPBASE, GRPBASE + NLINK * LINK_BLOCKS - 1, lo, hi - 1))


# source 里必须写 "the parent `X`" —— 平台靠这个措辞把节点自动挂到父节点的分解树上。
# （grp16 的 s43 从未提交过证明却已出现在父树的 80 个 children 里，说明挂树发生在
#   发布时，依据 source 的父引用，而不是靠提交证明。）
SOURCE_TMPL = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
               '1745-1749, https://doi.org/10.1096/S0025-5718-00-01290-4, Section 2 (the segmented '
               'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
               'contiguous block-range subgoal of the parent '
               '`Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s`')
SOURCE = SOURCE_TMPL % (PART, GRP)


def find_by_name(name):
    '按精确 theorem_name 找已存在的节点。'
    suffix = short(name)
    for off in (0, 100):
        try:
            r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (suffix, off))
        except Exception:
            return None
        for t in (r.get('theorems') or []):
            if t.get('theorem_name') == name:
                return t.get('theorem_id') or t.get('id')
        if len(r.get('theorems') or []) < 100:
            break
    return None


def node_status(tid):
    try:
        return g('/theorems/%s' % tid).get('status')
    except Exception:
        return None


def covered_proved(b0, nb):
    '区间标题检索：这段区块是否已被别的（平行）节点证过。'
    try:
        import p2m_block_search as BS
        idx = BS.load('block_index_%s.json' % GRP)
        return BS.covered_by_proved(idx, b0, nb)
    except Exception:
        return False, None


def submit_batch(problems, tag):
    '提交一批 problem。平台对速率敏感，失败退避重试一次。'
    try:
        r = post('/submit-problem', {'problems': problems})
    except Exception as e:
        log('%s submit-problem FAILED: %r' % (tag, e))
        time.sleep(BATCH_PAUSE)
        return 0, 1
    jobs = r.get('jobs') or []
    errs = r.get('errors') or []
    log('%s -> %d jobs, %d errors' % (tag, len(jobs), len(errs)))
    for e in errs[:2]:
        log('    err: %s' % str(e)[:150])
    if errs:
        time.sleep(RETRY_BACKOFF)
        try:
            r2 = post('/submit-problem', {'problems': problems})
            j2 = r2.get('jobs') or []
            log('  retry -> %d jobs, %d errors' % (len(j2), len(r2.get('errors') or [])))
            return len(j2), len(r2.get('errors') or [])
        except Exception:
            pass
    return len(jobs), len(errs)


def build_links(dry):
    links = {}
    for s in range(1, NLINK + 1):
        nm = link_name(s)
        lo = link_b0(s)
        hi = lo + LINK_BLOCKS
        tid = find_by_name(nm)
        if tid:
            links['s%02d' % s] = tid
            continue
        if dry:
            links['s%02d' % s] = None
            continue
        problems = [{
            'theorem_name': nm,
            'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s link %d of 80)'
                             % (lo, hi - 1, GRP, s),
            'formal_statement': theorem_body(short(nm), lo, hi),
            'natural_language_statement': natural_language(
                lo, hi, 'one of the 80 contiguous 500-block links',
                'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s' % (PART, GRP)),
            'preamble': PREAMBLE,
            'source': SOURCE,
            'tags': TAGS,
        }]
        n, e = submit_batch(problems, 'link s%02d' % s)
        links['s%02d' % s] = None
        time.sleep(BATCH_PAUSE)
    return links


def build_chunks(dry, links):
    ids = {}
    for s in range(1, NLINK + 1):
        first = 1 + (s - 1) * NCHUNK
        problems = []
        want = []
        for i in range(NCHUNK):
            k = first + i
            nm = chunk_name(k)
            lo = chunk_b0(k)
            hi = lo + CHUNK
            want.append((k, nm, lo, hi))
        missing = []
        for k, nm, lo, hi in want:
            tid = find_by_name(nm)
            if tid:
                ids[str(k)] = tid
            else:
                # 区块级守卫：若这段区块已被别的（平行）节点证过，就不必再建节点
                ok, _ = covered_proved(lo, CHUNK)
                if ok:
                    continue
                missing.append((k, nm, lo, hi))
        if not missing:
            continue
        if dry:
            log('s%02d: missing %d chunks' % (s, len(missing)))
            continue
        for k, nm, lo, hi in missing:
            problems.append({
                'theorem_name': nm,
                'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d of 2000)'
                                 % (lo, hi - 1, GRP, k),
                'formal_statement': theorem_body(short(nm), lo, hi),
                'natural_language_statement': natural_language(
                    lo, hi, 'one of the 25 contiguous 20-block chunks of link s%02d' % s,
                    'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_s%02d'
                    % (PART, GRP, s)),
                'preamble': PREAMBLE,
                'source': SOURCE,
                'tags': TAGS,
            })
        n, e = submit_batch(problems, 'chunks s%02d (k%d..k%d)' % (s, missing[0][0], missing[-1][0]))
        time.sleep(BATCH_PAUSE)
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--stage', default='all', choices=['all', 'links', 'chunks'])
    a = ap.parse_args()

    links = {}
    try:
        links.update(json.load(open(LINKS)))
    except Exception:
        pass
    log('已有 link 记录 %d' % len(links))

    if a.stage in ('all', 'links'):
        links.update({k: v for k, v in build_links(a.dry_run).items() if v})
        log('link 阶段完成：%d 个' % len([v for v in links.values() if v]))
        try:
            json.dump(links, open(LINKS, 'w'), indent=1, sort_keys=True)
        except Exception as e:
            log('写 links 失败: %r' % repr(e)[:80])

    ids = {}
    try:
        ids.update(json.load(open(IDS)))
    except Exception:
        pass
    if a.stage in ('all', 'chunks'):
        ids.update({k: v for k, v in build_chunks(a.dry_run, links).items() if v})
    log('chunk ids: %d' % len(ids))

    # 写 plan：CI 用 plan[KEY] 取 tid / b0
    plan = {}
    for k in sorted(ids, key=lambda x: int(x.rstrip('b'))):
        n = int(k.rstrip('b'))
        plan['%s_k%s' % (GRP, k)] = {'tid': ids[k], 'b0': chunk_b0(n),
                                    'link': 's%02d' % ((n - 1) // NCHUNK + 1),
                                    'name': chunk_name(n)}
    try:
        json.dump(ids, open(IDS, 'w'), indent=1, sort_keys=True)
        json.dump(plan, open(PLAN, 'w'), indent=1, sort_keys=True)
    except Exception as e:
        log('写 ids/plan 失败: %r' % repr(e)[:80])

    # 只交父节点归约证明的 link（还没 Proved 的）
    openl = {}
    for k, v in sorted(links.items()):
        if not v:
            continue
        st = node_status(v)
        if st != 'Proved':
            openl[k] = v
    try:
        json.dump(openl, open(OPEN_LINKS, 'w'), indent=1, sort_keys=True)
    except Exception:
        pass
    log('未证 link: %d' % len(openl))
    try:
        json.dump({GRP: '5c2dee28-e9e4-5bb8-9e56-02fa764316bb'}, open(PARENTS, 'w'), indent=1)
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())