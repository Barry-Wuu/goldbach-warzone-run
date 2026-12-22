#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""link 归约收口（plan 驱动）：某个 grp/part 下，凡是 25 个 chunk 全部 Proved 的
link，就把它证掉（import 25 个 chunk 定理 + by_cases 把 b 分派到唯一那个 chunk）。

为什么按 plan 而不是按分解树：link 的分解树是**提交 link 证明时**才建立的，
从没交过证明的 link（树是空的）就查不到自己的 chunk。plan 里每个 chunk 条目带
link 标签（sNN），据此可以反查每个 link 的 25 个 chunk。

用法:
    python p2m_close_links.py --plan chunk_plan_grp24.json --grp grp24 --part part_4 \
        [--submit]
"""
import argparse, json, os, re, sys, time, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, token

BASE = 'https://prove2.me/api/v1'
P = 'Richstein2001'


def log(*a):
    print('[close %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def scan_links(grp, part):
    pat = re.compile(r'range_1_' + part + r'_' + grp + r'_s(\d+)$')
    out = {}
    off = 0
    while off < 20000:
        r = g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (grp, off))
        ts = r.get('theorems') or []
        for t in ts:
            m = pat.search(t.get('theorem_name') or '')
            if m:
                out[int(m.group(1))] = (t.get('theorem_id'), t.get('status'),
                                        t.get('theorem_name'))
        if len(ts) < 200:
            break
        off += 200
    return out


def bounds_of(tid):
    st = g('/theorems/' + tid).get('formal_statement') or ''
    m = re.search(r'hlo : (\d+) <= b', st)
    m2 = re.search(r'hhi : b < (\d+)', st)
    return (int(m.group(1)) if m else None, int(m2.group(1)) if m2 else None)


def chunk_name(grp, part, k):
    return '%s.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s_k%04d' % (
        P, part, grp, k)


def build_sketch(link_tid, items):
    """items: [(b0, b1, 定理名, tid)] 已按块区间排序。"""
    lo, hi = bounds_of(link_tid)
    L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for _, _, nm, _ in items:
        L.append('import Theorems.Thm_' + nm.replace('.', '_'))
    L += ['', 'set_option maxRecDepth 200000',
          'theorem solution (b : Nat) (hb : b < 400000001)',
          '    (hlo : %d <= b) (hhi : b < %d) :' % (lo, hi),
          '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))',
          '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->',
          '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\',
          '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)',
          '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\',
          '          n = p + q := by']
    n = len(items)
    for i, (b0, b1, nm, _tid) in enumerate(items):
        call = 'exact %s b hb (by omega) ' % nm
        if i < n - 1:
            L.append('  by_cases hk%d : b < %d' % (i, b1))
            L.append('  ' + call + 'hk%d' % i)
        else:
            L.append('  ' + call + '(by omega)')
    return chr(10).join(L) + chr(10), lo, hi


def submit(tid, path, expl):
    bnd = '----wb' + uuid.uuid4().hex
    body = []
    for k, v in (('theorem_id', tid), ('proof_type', 'prove'), ('explanation', expl)):
        body.append(('--%s' % bnd + chr(13) + chr(10) +
                     'Content-Disposition: form-data; name="%s"' % k + chr(13) + chr(10) +
                     chr(13) + chr(10) + v + chr(13) + chr(10)).encode())
    body.append(('--%s' % bnd + chr(13) + chr(10) +
                 'Content-Disposition: form-data; name="file"; filename="solution.lean"' +
                 chr(13) + chr(10) + 'Content-Type: text/plain' + chr(13) + chr(10) +
                 chr(13) + chr(10)).encode())
    body.append(open(path, 'rb').read())
    body.append((chr(13) + chr(10) + '--%s--' % bnd + chr(13) + chr(10)).encode())
    req = urllib.request.Request(
        BASE + '/verify', data=b''.join(body), method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
                 'Content-Type': 'multipart/form-data; boundary=' + bnd})
    return json.loads(urllib.request.urlopen(req, timeout=180).read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True)
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--submit', action='store_true')
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    plan = json.load(open(os.path.join(WD, a.plan), encoding='utf-8'))
    links = scan_links(a.grp, a.part)
    log('%s %s：link %d 个' % (a.grp, a.part, len(links)))
    # plan -> link -> chunks
    bylink = {}
    for key, v in plan.items():
        if v.get('grp') != a.grp or v.get('part') != a.part:
            continue
        bylink.setdefault(v['link'], []).append((key, v))
    only = set(x.strip() for x in a.only.split(',') if x.strip())
    stat = {'proved': 0, 'ready': 0, 'wait': 0, 'nochunk': 0}
    for s in sorted(links):
        tid, st, name = links[s]
        if st == 'Proved':
            stat['proved'] += 1
            continue
        if only and name.split('_s')[-1] not in only and str(s) not in only:
            continue
        ch = bylink.get('s%02d' % s, [])
        if not ch:
            stat['nochunk'] += 1
            continue
        with ThreadPoolExecutor(max_workers=8) as ex:
            sts = list(ex.map(lambda kv: g('/theorems/' + kv[1]['tid']).get('status'), ch))
        if any(x != 'Proved' for x in sts):
            stat['wait'] += 1
            continue
        items = []
        for (key, v), cst in zip(ch, sts):
            lo, hi = bounds_of(v['tid'])
            k = int(key.split('_k')[-1])
            items.append((lo, hi, chunk_name(a.grp, a.part, k), v['tid']))
        items.sort(key=lambda x: (x[0] if x[0] is not None else 0))
        src, lo, hi = build_sketch(tid, items)
        out = os.path.join(WD, 'p2m_sketch_%s_%s_s%02d.lean' % (a.grp, a.part, s))
        open(out, 'w', encoding='utf-8').write(src)
        stat['ready'] += 1
        log('s%02d 就绪（%d chunk，%d bytes）' % (s, len(items), len(src.encode('utf-8'))))
        if not a.submit:
            continue
        expl = ('Reduction sketch for %s %s link s%02d (blocks %d-%d): import the %d chunk '
                'theorems and dispatch b to the unique chunk covering it by nested '
                'by_cases; each chunk is a 20-block direct certificate closed by '
                'RSFrame.block_of_cov.' % (a.grp, a.part, s, lo, hi, len(items)))
        try:
            r = submit(tid, out, expl)
            log('  submitted -> %s' % json.dumps(r)[:110])
        except Exception as e:
            log('  submit failed: %r' % (e,))
    log('统计: %s' % stat)


if __name__ == '__main__':
    main()
