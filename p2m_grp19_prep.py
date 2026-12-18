#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp19 战区备料：为 part_3_grp19 的未完成 link 建立 25 个 chunk 子节点。

现状（2026-12-18 普查）：
  * grp19 共 8100 个节点，8084 个已 Proved；
  * part_1_upper 与 part_2 全部 Proved；
  * part_3 只有 s65..s80 这 16 个 link 仍是 Open，它们还没有 chunk 子节点，
    其余 64 个 link 的 chunk 已全部 Proved。
  * 待办区间：块 52752000..52759999（16 link × 500 块 × 20 块/chunk = 400 个 chunk）。

本脚本幂等：已存在的 chunk 节点只登记，不重复创建。

用法：
  python p2m_grp19_prep.py            # 建节点 + 写 all_grp19_ids.json / chunk_plan_grp19.json
  python p2m_grp19_prep.py --dry-run  # 只看现状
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

LINK_IDS = os.path.join(WD, 'grp19_open_links.json')
IDS = os.path.join(WD, 'all_grp19_ids.json')
PLAN = os.path.join(WD, 'chunk_plan_grp19.json')

GRP = 'grp19'
PART = 'part_3'
GRPBASE = 52720000
LINK_BLOCKS = 500
CHUNK = 20
NCHUNK = 25
PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_' % (PART, GRP)
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ["computational-number-theory", "goldbach", "richstein", "sieve"]
# 平台对 submit-problem 的速率敏感：批量提交要留间隔，否则会被当场拒收
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '4'))
RETRY_BACKOFF = float(os.environ.get('P2M_RETRY_BACKOFF', '20'))


def log(*a):
    print('[prep %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def k_of(nm):
    m = re.search(r'_k(\d+)$', nm or '')
    return m.group(1) if m else None


def chunk_name(k):
    return PREFIX + 'k%04d' % k


def statement(k, lo, hi):
    short = 'segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_k%04d' % (PART, GRP, k)
    return """namespace Richstein2001
theorem %s (b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q := by sorry
end Richstein2001""" % (short, lo, hi)


def natural_language(k, lo, hi, link):
    return ("For every block index $b$ with\n\n$$\n%d\\le b<%d,\n$$\n\n"
            "every even integer $n$ with $\\max(4,10^6 b)\\le n\\le "
            "\\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, "
            "$2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to "
            "$2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)$] "
            "(\\x60GoldbachSieve.survivors\\x60).\n\n"
            "Role: one of the 25 contiguous 20-block chunks of link %s of "
            "\\x60Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s\\x60 "
            "(blocks %d-%d); the twenty consecutive block indices %d-%d are proved together in "
            "one file, as twenty self-contained coverage walks, one per block, each cut at the "
            "block boundary.\n\n"
            "Key steps: every prime \\x60q\\x60 used by the walk is certified by Pocklington's "
            "criterion, packaged as a Pocklington record $(a, R, f_i^{e_i})$ with the order "
            "condition $a^{F/f}\\not\\equiv 1 \\pmod q$; the frame \\x60RSFrame\\x60 re-derives "
            "primality of \\x60q\\x60 from the record alone, so no external primality table is "
            "trusted. The walk maintains an invariant: every even integer below the current "
            "position is already a sum $p + q$ with $p$ a prime $\\le 5569$, and the bitmask $M$ "
            "records which of the next even positions are covered. A step of length $d$ moves the "
            "position to $q + 3$ with $q = \\mathrm{pos} + d - 3$, requires the even positions in "
            "the step to be covered already, and then adds the translate $q + p$ for every prime "
            "$p \\le 5569$, i.e. the fixed mask \\x60SPM3\\x60."
            % (lo, hi, link, PART, GRP, GRPBASE, GRPBASE + 80 * LINK_BLOCKS - 1, lo, hi - 1))


def node_exists(name):
    """节点是否已经存在（已创建）。按精确 theorem_name 判定。"""
    suffix = name.rsplit('_', 1)[-1]
    for off in (0, 100):
        try:
            r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (suffix, off))
        except Exception:
            return None
        for t in r.get('theorems', []) or []:
            if t.get('theorem_name') == name:
                return t.get('theorem_id') or t.get('id')
        if len(r.get('theorems', []) or []) < 100:
            break
    return None


def link_proved(tid):
    """link 是否已证 —— 已证就整条跳过，不再为它建 chunk。"""
    try:
        return g('/theorems/%s' % tid).get('status') == 'Proved'
    except Exception:
        return False


def existing_ids():
    """扫出已存在的 chunk 节点（跳过已创建的）。"""
    ids = {}
    for q in ['%sk%04d' % (PREFIX, k) for k in (1601, 1625, 1650, 1675, 1700, 1725, 1750,
                                               1775, 1800, 1825, 1850, 1875, 1900, 1925,
                                               1950, 1975, 2000)]:
        for off in (0, 100, 200):
            try:
                r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (q, off))
            except Exception:
                break
            for t in r.get('theorems', []) or []:
                nm = t.get('theorem_name') or ''
                if nm.startswith(PREFIX):
                    k = k_of(nm)
                    if k:
                        ids[k] = t.get('theorem_id') or t.get('id')
            if len(r.get('theorems', []) or []) < 100:
                break
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    links = json.load(open(LINK_IDS))
    log('links: %d' % len(links))
    ids = {}
    try:
        ids.update(json.load(open(IDS)))
    except Exception:
        pass
    ids.update(existing_ids())
    log('known chunks: %d' % len(ids))

    plan = {}
    created = 0
    skipped = {}
    for label in sorted(links, key=lambda s: int(s[1:])):
        s = int(label[1:])
        link_b0 = GRPBASE + (s - 1) * LINK_BLOCKS
        first_k = 1 + (s - 1) * NCHUNK
        want = []
        for i in range(NCHUNK):
            k = first_k + i
            lo = link_b0 + i * CHUNK
            hi = lo + CHUNK
            want.append((k, lo, hi))
        # 跳过规则 1：link 已证 -> 整条跳过
        if link_proved(links[label]):
            log('%s: link 已证，跳过' % label)
            skipped['link_proved'] = skipped.get('link_proved', 0) + 1
            continue
        # 跳过规则 2：chunk 节点已存在 -> 不重复创建（并发查，避免 400 次串行等待）
        todo_exist = [(k, lo, hi) for k, lo, hi in want if str(k) not in ids]
        if todo_exist:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=10) as ex:
                tids = list(ex.map(lambda it: node_exists(chunk_name(it[0])), todo_exist))
            missing = []
            for (k, lo, hi), tid in zip(todo_exist, tids):
                if tid:
                    ids[str(k)] = tid
                    skipped['node_exists'] = skipped.get('node_exists', 0) + 1
                else:
                    missing.append((k, lo, hi))
        else:
            missing = []
        if not missing:
            continue
        log('%s: missing %d chunks (k%d..k%d)' % (label, len(missing), missing[0][0], missing[-1][0]))
        if a.dry_run:
            continue
        problems = []
        for k, lo, hi in missing:
            problems.append({
                'theorem_name': chunk_name(k),
                'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d of 2000)'
                                 % (lo, hi - 1, GRP, k),
                'formal_statement': statement(k, lo, hi),
                'natural_language_statement': natural_language(k, lo, hi, label),
                'preamble': PREAMBLE,
                'source': ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
                           '1745-1749, https://doi.org/10.1096/S0025-5718-00-01290-4, Section 2 (the segmented '
                           'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
                           'contiguous block-range subgoal of link %s of '
                           '\\x60Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s\\x60')
                          % (label, PART, GRP),
                'tags': TAGS,
            })
        # 批量提交要节流：平台会因提交速率过高当场拒收（名字被占住却没建出节点，
        # 之后只能报 "already exists"）。每批之间留出间隔，并逐批记录 errors。
        try:
            r = post('/submit-problem', {'problems': problems})
            jobs = r.get('jobs', []) or []
            errs = r.get('errors', []) or []
            log('submit-problem %s -> %d jobs, %d errors' % (label, len(jobs), len(errs)))
            for e in errs[:3]:
                log('    err: %s' % str(e)[:160])
            created += len(jobs)
            skipped['submit_rejected'] = skipped.get('submit_rejected', 0) + len(errs)
            if errs:
                # 拒收的条目名字可能已被占住；退避后重试一次，仍不行就走 b 变体
                time.sleep(RETRY_BACKOFF)
                r2 = post('/submit-problem', {'problems': problems})
                j2 = r2.get('jobs', []) or []
                log('  retry %s -> %d jobs, %d errors' % (label, len(j2), len(r2.get('errors', []) or [])))
                created += len(j2)
            time.sleep(BATCH_PAUSE)
        except Exception as e:
            log('submit-problem %s FAILED: %r' % (label, e))
            time.sleep(BATCH_PAUSE)

    for label in sorted(links, key=lambda s: int(s[1:])):
        s = int(label[1:])
        link_b0 = GRPBASE + (s - 1) * LINK_BLOCKS
        for i in range(NCHUNK):
            k = 1 + (s - 1) * NCHUNK + i
            plan['grp19_k%04d' % k] = {
                'tid': ids.get(str(k)),
                'b0': link_b0 + i * CHUNK,
                'link': label,
                'name': chunk_name(k),
            }
    json.dump(ids, open(IDS, 'w'), indent=1, sort_keys=True)
    json.dump(plan, open(PLAN, 'w'), indent=1, sort_keys=True)
    log('created=%d  ids=%d  plan=%d  skipped=%s'
        % (created, len(ids), len(plan), json.dumps(skipped, ensure_ascii=False)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
