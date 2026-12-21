#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给 grp22 part_4 的 link s70 / s76 生成并提交「归约 sketch」。

link 节点（500 块）的证明 = import 25 个已证 chunk 定理 + by_cases 把 b 分派到
唯一那个 chunk。平台判 SKETCH_ACCEPTED 即把 link 标成 Proved。

用法:
    python mk_link_sketch.py [--submit] [--link s70|s76|all]
"""
import argparse, json, os, sys, urllib.request, uuid

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, token

PLAN = os.environ.get('P2M_PLAN') or os.path.join(WD, 'chunk_plan_grp22_s70s76.json')
LINKS = {
    's70': '29a0ecdb-35c0-5248-b24f-c178c9f99a8b',
    's76': 'a95a420f-4901-5133-8974-2d1c682c45d8',
}
P = 'Richstein2001'
CHUNK_PREFIX = 'segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp22_'
BASE = 'https://prove2.me/api/v1'


def chunks_of(link):
    plan = json.load(open(PLAN, encoding='utf-8'))
    out = []
    for k, v in plan.items():
        if v.get('link') != link:
            continue
        out.append((int(v['b0']), '%s.%s%s' % (P, CHUNK_PREFIX, k.split('_')[-1]),
                    v['tid']))
    out.sort()
    return out


def gen(link, items):
    b0 = items[0][0]
    b1 = items[-1][0] + 20
    L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for _, nm, _tid in items:
        L.append('import Theorems.Thm_' + nm.replace('.', '_'))
    L += ['', 'set_option maxRecDepth 200000',
          'theorem solution (b : Nat) (hb : b < 400000001)',
          '    (hlo : %d <= b) (hhi : b < %d) :' % (b0, b1),
          '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))',
          '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->',
          '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\',
          '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)',
          '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\',
          '          n = p + q := by']
    npc = len(items)
    for i, (cb0, nm, _tid) in enumerate(items):
        bound = cb0 + 20
        call = 'exact %s b hb (by omega) ' % nm
        if i < npc - 1:
            L.append('  by_cases hk%d : b < %d' % (i, bound))
            L.append('  ' + call + 'hk%d' % i)
        else:
            L.append('  ' + call + '(by omega)')
    return chr(10).join(L) + chr(10)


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
    r = json.loads(urllib.request.urlopen(req, timeout=180).read())
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--submit', action='store_true')
    ap.add_argument('--link', default='all')
    a = ap.parse_args()
    links = list(LINKS) if a.link == 'all' else [x.strip() for x in a.link.split(',') if x.strip()]
    for link in links:
        tid = LINKS[link]
        items = chunks_of(link)
        node = g('/theorems/' + tid)
        print('=== link %s tid=%s status=%s chunks=%d'
              % (link, tid, node.get('status'), len(items)))
        if node.get('status') == 'Proved':
            print('  already Proved, skip')
            continue
        sts = {}
        for cb0, nm, ctid in items:
            sts[nm] = g('/theorems/' + ctid).get('status')
        bad = [(n, s) for n, s in sts.items() if s != 'Proved']
        print('  chunks not Proved: %d %s' % (len(bad), bad[:5]))
        if bad:
            print('  hold')
            continue
        src = gen(link, items)
        out = os.path.join(WD, 'p2m_sketch_grp22_%s.lean' % link)
        open(out, 'w', encoding='utf-8').write(src)
        print('  wrote %s (%d bytes)' % (out, len(src.encode('utf-8'))))
        if not a.submit:
            continue
        expl = ('Reduction sketch for grp22 part_4 link %s (blocks %d-%d): import the '
                '25 chunk theorems and dispatch b to the unique chunk covering it by '
                'nested by_cases; each chunk is a 20-block direct certificate closed by '
                'RSFrame.block_of_cov.' % (link, items[0][0], items[-1][0] + 20))
        r = submit(tid, out, expl)
        print('  submitted ->', json.dumps(r)[:300])


if __name__ == '__main__':
    main()
