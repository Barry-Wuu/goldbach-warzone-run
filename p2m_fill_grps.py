#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补全「百万块战区 -> 25 个子 grp」这一层：建缺失的 grp，并投 part->25grp 的 sketch。

层级（平台现状）：
    Richstein2001.segmented_sieve_block_witnesses_chunk_1   (b < 400000001)
      chunk_0..chunk_6                                        (每个 50M 块)
        range_1..range_5                                     (每个 10M 块)
          part_N                                             (每个 1M 块 = 百万块战区)
            grp01..grp25                                     (每个 40 000 块)   <- 本脚本负责这一层
              s01..s80                                       (每个 500 块)
                k0001..k0025                                (每个 20 块)

平台挂树规则：**source 里写明父节点全名**，发布时自动挂到父的分解树
（见 p2m_grp03_prep.py 的说明）。所以建 grp 只要 source 指名父节点即可。

用法：
    python p2m_fill_grps.py --census tree.json          # 全量补全 + 投 sketch
    python p2m_fill_grps.py --part-tid <tid>            # 只处理一个百万块战区
    python p2m_fill_grps.py --part-tid <tid> --dry-run  # 只打印要建什么
"""
import argparse, json, os, re, sys, time, urllib.request, uuid

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post, token

NS = 'Richstein2001'
GRP_BLOCKS = 40000
NGRP = 25
MILLION = 1000000
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '3'))
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ["computational-number-theory", "goldbach", "richstein", "sieve"]
SOURCE_HEAD = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
               '1745-1749, https://doi.org/10.1096/S0025-5718-00-01290-4, Section 2 (the segmented '
               'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
               'contiguous block-range subgoal of the parent ')
BT = chr(96)


def log(*a):
    print('[fill-grps %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def formal(short, lo, hi):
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


def nl(lo, hi, part_full, part_lo, part_hi, idx):
    t = ("For every block index $b$ with\n\n$$\n%d\\le b<%d,\n$$\n\n"
         "every even integer $n$ with $\\max(4,10^6 b)\\le n\\le "
         "\\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, "
         "$2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to "
         "$2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)]$ "
         "(" + BT + "GoldbachSieve.survivors" + BT + ").\n\n"
         "Role: grp %d of 25 of " + BT + "%s" + BT + " (blocks %d to %d); the grps tile that "
         "range end to end. It is itself split into 80 contiguous links of 500 blocks "
         "(" + BT + "%s_grp%02d_sSS" + BT + ", SS = 01..80).")
    return t % (lo, hi, idx, part_full, part_lo, part_hi - 1, part_full, idx)


def grp_problem(part_full, part_lo, part_hi, idx):
    short = part_full.split('.', 1)[1] + '_grp%02d' % idx
    lo = part_lo + (idx - 1) * GRP_BLOCKS
    hi = lo + GRP_BLOCKS
    return {
        'theorem_name': NS + '.' + short,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (grp %d of 25)'
                         % (lo, hi - 1, idx),
        'formal_statement': formal(short, lo, hi),
        'natural_language_statement': nl(lo, hi, part_full, part_lo, part_hi, idx),
        'preamble': PREAMBLE,
        'source': SOURCE_HEAD + BT + part_full + BT,
        'tags': TAGS,
    }


def parse_bounds(fs):
    """从 formal_statement 里取 (lo, hi)。

    平台上的写法不统一：
      (hlo : 51000000 <= b) (hhi : b < 51040000)
      (hlo : Nat.le 290000000 b) (hhi : Nat.lt b 291000000)
      (hlo : LE.le 340000000 b) (hhi : b < 341000000)
    """
    lo = hi = None
    m = re.search(r'hlo\s*:\s*(?:Nat\.le|LE\.le)?\s*(\d+)', fs)
    if m:
        lo = int(m.group(1))
    m = re.search(r'hhi\s*:\s*(?:Nat\.lt)?\s*b\s*(?:<)?\s*(\d+)', fs)
    if m:
        hi = int(m.group(1))
    return lo, hi


def meta(tid):
    t = g('/theorems/' + tid)
    fs = (t.get('formal_statement') or '')
    lo, hi = parse_bounds(fs)
    return {'tid': tid, 'name': t.get('theorem_name'), 'status': t.get('status'),
            'lo': lo, 'hi': hi, 'width': (hi - lo) if (lo is not None and hi is not None) else None}


def children(tid):
    try:
        r = g('/theorems/%s/decompositions' % tid)
    except Exception:
        return []
    best = []
    for d in (r.get('decompositions') or []):
        if d.get('deprecated_at'):
            continue
        kk = [c for c in (d.get('children') or []) if c.get('theorem_name')]
        if len(kk) > len(best):
            best = kk
    return best


def existing_grps(tid):
    """已存在的 grp -> {序号: (全名, tid)}"""
    out = {}
    for c in children(tid):
        nm = c.get('theorem_name') or ''
        m = re.search(r'_grp(\d{2})$', nm)
        if m:
            out[int(m.group(1))] = (nm, c.get('theorem_id') or c.get('id'))
    return out


def submit_problems(problems, tag):
    try:
        r = post('/submit-problem', {'problems': problems})
    except Exception as e:
        log('%s submit-problem FAILED %r' % (tag, repr(e)[:120]))
        return []
    jobs = r.get('jobs') or []
    errs = r.get('errors') or []
    log('%s -> %d queued, %d errors' % (tag, len(jobs), len(errs)))
    for e in errs[:3]:
        log('   err %s' % str(e)[:160])
    return jobs


def wait_jobs(jobs, tag, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        done = True
        for j in jobs:
            jid = j.get('job_id') or j.get('id')
            if not jid:
                continue
            st = g('/publish-jobs/%s' % jid).get('status')
            if st not in ('PUBLISHED', 'FAILED', 'ERROR'):
                done = False
        if done:
            log('%s jobs settled' % tag)
            return True
        time.sleep(10)
    log('%s jobs timeout' % tag)
    return False


def make_sketch(part_full, part_lo, part_hi, kids):
    """part -> 25 个 grp 的归约 sketch（照 part_3 已接受证明的画风）。"""
    L = ['import Definitions.Def_GoldbachSieve', 'import Mathlib.Algebra.Ring.Parity']
    order = sorted(kids)
    for idx in order:
        L.append('import Theorems.Thm_' + kids[idx][0].replace('.', '_'))
    L.append('')
    # 注意：Python 里 '%' 的优先级高于 '+'，下面必须整体加括号再格式化，
    # 否则 '%d' 会只作用于最后一个相邻字面量、参数错位（2026-12-21 踩过）。
    L.append(('/-! Reduction of ' + BT + '%s' + BT + ' (blocks [%d, %d)) to %d contiguous children; '
              'a balanced case split on b selects the child, whose statement is the '
              "parent's with only the hlo / hhi bounds changed. -/") % (part_full, part_lo, part_hi, len(order)))
    L.append('')
    L.append('theorem solution (b : Nat) (hb : b < 400000001)')
    L.append('    (hlo : %d <= b) (hhi : b < %d) :' % (part_lo, part_hi))
    L.append('    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))')
    L.append('      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->')
    L.append('      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\')
    L.append('        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)')
    L.append('          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\')
    L.append('          n = p + q := by')

    def emit(a, b, level):
        ind = '  ' * max(1, level)
        bul = '' if level == 0 else '· '
        if a == b:
            L.append(ind + bul + 'exact %s b hb (by omega) (by omega)' % kids[order[a]][0])
            return
        mid = (a + b) // 2
        bound = kids[order[mid + 1]][2]
        L.append(ind + bul + 'rcases Nat.lt_or_ge b %d with h%d | h%d' % (bound, mid, mid))
        emit(a, mid, level + 1)
        emit(mid + 1, b, level + 1)

    emit(0, len(order) - 1, 0)
    L.append('')
    return chr(10).join(L)


def submit_sketch(tid, part_full, part_lo, part_hi, kids, dry=False, force=False):
    try:
        import p2m_coop
        if not force and p2m_coop.sketch_exists(tid):
            log('sketch already exists on %s -> skip' % part_full)
            return 'SKIPPED'
    except Exception as e:
        log('sketch_exists check skipped: %r' % e)
    sol = make_sketch(part_full, part_lo, part_hi, kids)
    path = os.path.join(WD, 'p2m_sketch_%s.lean' % part_full.split('.')[-1])
    open(path, 'w', encoding='utf-8').write(sol)
    log('sketch written %s (%d chars)' % (path, len(sol)))
    if dry:
        return 'DRY'
    expl = (('Reduction of ' + BT + '%s' + BT + ' (blocks [%d, %d)) to its %d contiguous '
             'nodes; a balanced case split on b selects the group covering it, whose statement '
             "is the parent's with only the hlo / hhi bounds changed.") % (part_full, part_lo, part_hi, len(kids)))
    bnd = '----wb' + uuid.uuid4().hex
    parts = []
    for k, v in [('theorem_id', tid), ('proof_type', 'prove'), ('explanation', expl)]:
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                      % (bnd, k, v)).encode())
    parts.append(('--%s\r\nContent-Disposition: form-data; name="file"; '
                  'filename="solution.lean"\r\nContent-Type: text/plain\r\n\r\n' % bnd).encode())
    parts.append(sol.encode())
    parts.append(('\r\n--%s--\r\n' % bnd).encode())
    req = urllib.request.Request('https://prove2.me/api/v1/verify', data=b''.join(parts),
                                 method='POST',
                                 headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
                                          'Content-Type': 'multipart/form-data; boundary=' + bnd})
    r = json.loads(urllib.request.urlopen(req, timeout=300).read())
    sid = r.get('submission_id')
    log('sketch submitted %s %s' % (sid, r.get('status')))
    TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
    for i in range(180):
        v = g('/verify?submission_id=' + sid)
        st = v.get('status')
        if st in TERM:
            log('sketch -> %s %s' % (st, (v.get('error_message') or '')[:300]))
            return st
        time.sleep(10)
    return 'PENDING'


def process_part(tid, dry=False):
    """补全一个百万块战区：建齐 25 个 grp，然后投 part->25grp 的 sketch。

    平台挂树机制：**sketch 的 import 才是挂树的那一步** ——
    grp 节点建好后只是「存在」，提交引用它们的 sketch 之后，
    平台才会把它们挂进父节点的 decomposition（见 p2m_ensure.py 的说明）。
    """
    m = meta(tid)
    part_full = m['name']
    part_lo, part_hi = m['lo'], m['hi']
    if part_lo is None:
        log('!! no bounds for %s' % part_full)
        return None
    have = existing_grps(tid)
    allch = children(tid)
    log('%s [%d,%d) status=%s grps_attached=%d/25 children=%d'
        % (part_full, part_lo, part_hi, m['status'], len(have), len(allch)))
    # 已经用别的结构拆开（lower/upper 等）且已 Proved 的 part，不要再插 25 个 grp。
    if m['status'] == 'Proved' and len(have) < NGRP and allch:
        log('   already Proved with %d non-grp children -> skip' % len(allch))
        return have
    if dry:
        log('   would ensure grps 1..25 and submit the sketch')
        return have
    # 建齐 25 个 grp：已存在的名字平台会回 "already exists"，直接忽略。
    probs = [grp_problem(part_full, part_lo, part_hi, i) for i in range(1, NGRP + 1)]
    jobs = submit_problems(probs, '%s grps' % part_full.split('.')[-1])
    if jobs:
        wait_jobs(jobs, '%s grps' % part_full.split('.')[-1])
    time.sleep(BATCH_PAUSE)
    have = existing_grps(tid)
    if len(have) < NGRP:
        log('   grps attached %d/25 (they may exist but not be attached yet)' % len(have))
    kids = {i: (part_full + '_grp%02d' % i, None, part_lo + (i - 1) * GRP_BLOCKS)
            for i in range(1, NGRP + 1)}
    if m['status'] == 'Proved':
        log('   part already Proved -> skip sketch')
        return have
    st = submit_sketch(tid, part_full, part_lo, part_hi, kids, dry=dry)
    log('   sketch result: %s' % st)
    time.sleep(2)
    after = existing_grps(tid)
    log('   after sketch: grps_attached=%d/25' % len(after))
    return after


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--part-tid', default=None)
    ap.add_argument('--census', default=None, help='walk_tree.py 产出的 tree.json')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    tids = []
    if a.part_tid:
        tids = [a.part_tid]
    elif a.census:
        nodes = json.load(open(a.census))
        for tid, v in nodes.items():
            if v.get('width') == MILLION:
                tids.append(tid)
        log('census: %d million-block nodes' % len(tids))
    else:
        ap.error('--part-tid or --census required')
    if a.limit:
        tids = tids[:a.limit]
    for tid in tids:
        try:
            process_part(tid, dry=a.dry_run)
        except Exception as e:
            log('ERROR on %s: %r' % (tid, repr(e)[:200]))
        time.sleep(1)


if __name__ == '__main__':
    main()

