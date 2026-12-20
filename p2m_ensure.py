#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""幂等工具：chunk 节点 / sketch 的去重创建（多 agent 并行时防重复、防白干）。

规则（重要，所有执行方都要遵守）：
1. 建 chunk 节点前先按名字搜索（`..._grpXX_kNNNN`）：别人已建过 → 直接复用其
   theorem_id，绝不重复创建。
2. 挂 sketch 前先查 `GET /theorems/:id/decompositions`：已有 children（有人挂过）
   → 跳过，不重复提交。
3. sketch 会 import 该 link 的**全部** chunk 节点——包括别人已经证明的；
   已 Proved 的 chunk 由 pipeline 的 stage 0（GET /theorems/:id → Proved → skip）
   自动跳过，不会重复证明。

用法（环境变量 P2M_API_KEY 必须设置）：
  # 建/补齐一个 link 的 chunk 节点（specs: k:起始块 逗号分隔；已存在的不建）
  python3 p2m_ensure.py nodes --group grp23 --link 65 \
      --specs 1636:52913000,1637:52913020,...

  # 给一个 link 挂 sketch（自动发现该 link 全部 chunk，含别人已证的）
  python3 p2m_ensure.py sketch --group grp23 --link 65 --link-lo 52913000
"""
import argparse, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2m_ci_api import g, post

PRE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ["computational-number-theory", "goldbach", "richstein", "sieve"]
SRC = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
       '1745-1749, https://doi.org/10.1090/S0025-5718-00-01290-4, Section 2 (the segmented '
       'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
       'contiguous block-range subgoal of the parent `Richstein2001.'
       'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_%s_s%s`')

NL_TPL = """For every block index $b$ with

$$
@@LO@@\\le b<@@HI@@,
$$

every even integer $n$ with $\\max(4,10^6 b)\\le n\\le \\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, $2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to $2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)]$ (`GoldbachSieve.survivors`).

Role: one of the 25 contiguous 20-block chunks of `Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_@@GROUP@@_s@@LINK@@` (blocks @@LINKLO@@-@@LINKHI@@); the twenty consecutive block indices @@LO@@-@@LO1@@ are proved together in one file, as twenty self-contained coverage walks, one per block, each cut at the block boundary.

Key steps: every prime `q` used by the walk is certified by Pocklington's criterion, packaged as a Pocklington record $(a, R, f_i^{e_i})$ with the order condition $a^{F/f}\\not\\equiv 1 \\pmod q$; the frame `RSFrame` re-derives primality of `q` from the record alone, so no external primality table is trusted. The walk maintains an invariant: every even integer below the current position is already a sum $p + q$ with $p$ a prime $\\le 5569$, and the bitmask $M$ records which of the next even positions are covered. A step of length $d$ moves the position to $q + 3$ with $q = \\mathrm{pos} + d - 3$, requires the even positions in the step to be covered already, and then adds the translate $q + p$ for every prime $p \\le 5569$, i.e. the fixed mask `SPM3`."""

FULLNAME = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_%s_k%04d'


def short(group, k):
    return 'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_%s_k%04d' % (group, k)


# ---------------- 节点 ----------------

def find_node(group, k):
    """按全名搜索；已存在返回 theorem_id，否则 None。"""
    r = g('/theorems?q=%s_k%04d&status=&limit=30&offset=0' % (group, k))
    for t in r.get('theorems', []):
        if t.get('theorem_name', '').endswith('_%s_k%04d' % (group, k)):
            return t['theorem_id']
    return None


def stmt(short_name, lo, hi):
    return ('namespace Richstein2001\n'
            'theorem %s\n'
            '    (b : Nat) (hb : b < 400000001)\n'
            '    (hlo : %d <= b) (hhi : b < %d) :\n'
            '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))\n'
            '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->\n'
            '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\\n'
            '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)\n'
            '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\\n'
            '          n = p + q := by sorry\n'
            'end Richstein2001') % (short_name, lo, hi)


def problem(group, link, k, blo):
    lo, hi = blo, blo + 20
    link_lo = blo - (blo % 500) if link is None else None
    # link_lo 由调用方传入更稳；这里从 link 序号推（grp23: 52884000 + (nn-9)*500）
    nl = (NL_TPL.replace('@@GROUP@@', group).replace('@@LINK@@', '%02d' % link)
          .replace('@@LINKLO@@', str(LINK_LO)).replace('@@LINKHI@@', str(LINK_LO + 500))
          .replace('@@LO@@', str(lo)).replace('@@LO1@@', str(lo + 19)).replace('@@HI@@', str(hi)))
    sn = short(group, k)
    return {
        'theorem_name': 'Richstein2001.' + sn,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d of 2000)' % (lo, lo + 19, group, k),
        'formal_statement': stmt(sn, lo, hi),
        'natural_language_statement': nl,
        'preamble': PRE,
        'source': SRC % (group, '%02d' % link),
        'tags': TAGS,
    }


LINK_LO = None   # 由 cmd 定义（grp23: 52884000 + (nn-9)*500）


def cmd_nodes(args):
    global LINK_LO
    LINK_LO = args.link_lo if args.link_lo else 52884000 + (args.link - 9) * 500
    specs = []
    for part in args.specs.split(','):
        k, blo = part.strip().split(':')
        specs.append((int(k), int(blo)))
    tids, missing = {}, []
    for k, blo in specs:
        tid = find_node(args.group, k)
        if tid:
            tids[k] = tid
            print('k%04d exists %s' % (k, tid))
        else:
            missing.append((k, blo))
    if missing:
        probs = [problem(args.group, args.link, k, blo) for k, blo in missing]
        r = post('/submit-problem', {'problems': probs})
        jobs = r.get('jobs') or []
        print('created %d nodes, polling...' % len(jobs))
        t0 = time.time()
        while time.time() - t0 < 300:
            done = True
            for j in jobs:
                d = g('/publish-jobs/' + j['job_id'])
                if d.get('status') not in ('PUBLISHED', 'FAILED', 'ERROR'):
                    done = False
                elif d.get('status') == 'PUBLISHED' and d.get('theorem_id'):
                    # job 的 name 形如 ..._kNNNN
                    m = re.search(r'_k(\d+)$', j.get('name', ''))
                    if m:
                        tids[int(m.group(1))] = d['theorem_id']
            if done:
                break
            time.sleep(8)
    print(json.dumps({'%04d' % k: v for k, v in sorted(tids.items())}, indent=1))
    miss = [k for k, _ in specs if k not in tids]
    if miss:
        print('STILL MISSING:', miss)
        sys.exit(1)


# ---------------- sketch ----------------

def discover_link_chunks(group, link_lo):
    """按 theorem_title 的 blocks X-Y 发现属于 [link_lo, link_lo+500) 的全部 chunk。
    返回 [(blo, k, tid)] 按块序。"""
    out = []
    off = 0
    pat = re.compile(r'blocks (\d+)-(\d+) \(%s chunk (\d+) of' % group)
    while True:
        r = g('/theorems?q=%s_k&status=&limit=100&offset=%d' % (group, off))
        th = r.get('theorems', [])
        for t in th:
            m = pat.search(t.get('theorem_title', ''))
            if not m:
                continue
            blo = int(m.group(1))
            if link_lo <= blo < link_lo + 500:
                out.append((blo, int(m.group(2)), t['theorem_id']))
        if len(th) < 100:
            break
        off += 100
        if off > 12000:
            break
    return sorted(out)


def sketch_children_exists(link_tid):
    r = g('/theorems/' + link_tid + '/decompositions')
    for dec in r.get('decompositions', []):
        if dec.get('children'):
            return True
    return False


def build_sketch(group, link, link_lo, chunks):
    B0 = link_lo
    L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for _, k, _tid in chunks:
        nm = FULLNAME % (group, k)
        L.append('import Theorems.Thm_' + nm.replace('.', '_'))
    L += ['', 'set_option maxRecDepth 200000',
          'theorem solution (b : Nat) (hb : b < 400000001)',
          '    (hlo : %d <= b) (hhi : b < %d) :' % (B0, B0 + 500),
          '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))\n'
          '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->\n'
          '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\\n'
          '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)\n'
          '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\\n'
          '          n = p + q := by']
    # 扁平排版：所有 · 与 by 同级（2 空格），· 与其后的 by_cases 连写、不空行。
    # 仅为排版，语义不变（bullet 聚焦 goal，缩进不参与语义）。
    n = len(chunks)
    for i, (blo, k, _tid) in enumerate(chunks):
        nm = FULLNAME % (group, k)
        call = 'exact %s b hb (by omega) ' % nm
        if i == 0:
            L.append('  by_cases hk0 : b < %d' % (blo + 20))
            L.append('  · ' + call + 'hk0')
        elif i < n - 1:
            L.append('  · by_cases hk%d : b < %d' % (i, blo + 20))
            L.append('  · ' + call + 'hk%d' % i)
        else:
            L.append('  · ' + call + '(by omega)')
    return '\n'.join(L) + '\n'


def cmd_sketch(args):
    allth = g('/theorems?q=%s_s%02d&status=&limit=20&offset=0' % (args.group, args.link))
    link_tid = None
    for t in allth.get('theorems', []):
        if t.get('theorem_name', '').endswith('_%s_s%02d' % (args.group, args.link)):
            link_tid = t['theorem_id']
            break
    if not link_tid:
        print('link theorem not found')
        sys.exit(1)
    if sketch_children_exists(link_tid):
        print('sketch already attached (decomposition has children) -> skip')
        return
    link_lo = args.link_lo if args.link_lo else 52884000 + (args.link - 9) * 500
    chunks = discover_link_chunks(args.group, link_lo)
    if not chunks:
        print('no chunk nodes discovered for this link')
        sys.exit(1)
    # 缺节点的先补建
    have = {k for _, k, _ in chunks}
    print('discovered %d chunks' % len(chunks))
    if args.build_nodes:
        lo0 = link_lo
        missing = [(k, lo0 + 20 * i) for i, k in enumerate(
            [args.k_start + i for i in range(25)]) if k not in have] if args.k_start else []
        if missing:
            print('missing %d nodes, run: p2m_ensure.py nodes ... first' % len(missing))
            sys.exit(1)
    sp = '/tmp/sketch_%s_s%02d.lean' % (args.group, args.link)
    open(sp, 'w').write(build_sketch(args.group, args.link, link_lo, chunks))
    expl = ('Reduction sketch for link s%02d (blocks %d-%d): import the %d chunk theorems '
            '(including already-proved ones) and dispatch b by nested by_cases.'
            % (args.link, link_lo, link_lo + 499, len(chunks)))
    import uuid
    bnd = '----wb' + uuid.uuid4().hex
    body = []
    for kk, vv in (('theorem_id', link_tid), ('proof_type', 'prove'), ('explanation', expl)):
        body.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                     % (bnd, kk, vv)).encode())
    body.append(('--%s\r\nContent-Disposition: form-data; name="file"; filename="solution.lean"\r\n'
                 'Content-Type: text/plain\r\n\r\n' % bnd).encode())
    body.append(open(sp, 'rb').read())
    body.append(('\r\n--%s--\r\n' % bnd).encode())
    import urllib.request
    req = urllib.request.Request('https://prove2.me/api/v1/verify', data=b''.join(body), method='POST', headers={
        'User-Agent': 'x', 'Authorization': 'Bearer ' + __import__('p2m_ci_api').token(),
        'Content-Type': 'multipart/form-data; boundary=' + bnd})
    r = json.loads(urllib.request.urlopen(req, timeout=180).read())
    print('submitted', r.get('submission_id'), r.get('status'))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p1 = sub.add_parser('nodes')
    p1.add_argument('--group', default='grp23')
    p1.add_argument('--link', type=int, required=True)
    p1.add_argument('--specs', required=True, help='k:blo 逗号分隔')
    p1.add_argument('--link-lo', type=int, default=0)
    p1.set_defaults(fn=cmd_nodes)
    p2 = sub.add_parser('sketch')
    p2.add_argument('--group', default='grp23')
    p2.add_argument('--link', type=int, required=True)
    p2.add_argument('--link-lo', type=int, default=0)
    p2.set_defaults(fn=cmd_sketch)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
