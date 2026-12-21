# -*- coding: utf-8 -*-
"""生成 link 节点 solution：import N 个 20 块 definition，按 b 的范围嵌套分派。

用法: python3 make_link_sol.py <LO> <HI> <nper> <out.lean> [DefPrefix]
"""
import io, sys

LO = int(sys.argv[1]); HI = int(sys.argv[2]); NPER = int(sys.argv[3])
OUT = sys.argv[4]; PREFIX = sys.argv[5] if len(sys.argv) > 5 else 'Chunk'

pkgs = list(range(LO, HI, NPER))
assert pkgs[-1] + NPER == HI, (pkgs[-1], NPER, HI)

L = []
for b in pkgs:
    L.append('import Definitions.Def_%s%d' % (PREFIX, b))
L.append('set_option maxHeartbeats 80000000')
L.append('set_option maxRecDepth 1000000')
L.append('')
STMT = ("(b : Nat) (hb : b < 400000001)" + chr(10) +
        "    (hlo : %d <= b) (hhi : b < %d) :" % (LO, HI) + chr(10) +
        "    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))" + chr(10) +
        "      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->" + chr(10) +
        "      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\" + chr(10) +
        "        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)" + chr(10) +
        "          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\" + chr(10) +
        "          n = p + q")
L.append('theorem solution ' + STMT + ' := by')
for i, b in enumerate(pkgs):
    nxt = b + NPER
    L.append('  rcases Nat.lt_or_ge b %d with h%d | h%d' % (nxt, i, i))
    if i == 0:
        L.append('  · exact %s%d.chunk_%d b hb hlo (by omega)' % (PREFIX, b, b))
    elif i == len(pkgs) - 1:
        L.append('  · exact %s%d.chunk_%d b hb (by omega) (by omega)' % (PREFIX, b, b))
        L.append('  · omega')
    else:
        L.append('  · exact %s%d.chunk_%d b hb (by omega) (by omega)' % (PREFIX, b, b))
src = chr(10).join(L) + chr(10)
io.open(OUT, 'w', encoding='utf-8').write(src)
print('%s: %d packages, bytes=%d' % (OUT, len(pkgs), len(src.encode())))
