# -*- coding: utf-8 -*-
"""生成「证书数据 definition」：DS(hex/b93) + PEOFFS + MES + FUELS。

用法: python3 gen_def.py <B0> <NB> <Name> <out.lean> [hex|b93]
"""
import json, os, sys

WD = '/workspace/warzone_ci/'
B0 = int(sys.argv[1]); NB = int(sys.argv[2]); NAME = sys.argv[3]
OUT = sys.argv[4]; MODE = (sys.argv[5] if len(sys.argv) > 5 else 'hex')

ALPHA93 = ''.join(chr(c) for c in range(32, 127) if c not in (34, 92))
assert len(ALPHA93) == 93

def b93(n):
    if n == 0:
        return ALPHA93[0]
    out = []
    while n:
        n, r = divmod(n, 93)
        out.append(ALPHA93[r])
    return ''.join(reversed(out))

blocks = [json.load(open(WD + 'p2m_block_%d_packed.json' % B, encoding='utf-8'))
          for B in range(B0, B0 + NB)]

def me_expr(P):
    Me = P['finalM']; mx = Me[2:]
    k = len(mx) - len(mx.rstrip('5'))
    prefix = mx[:len(mx) - k]
    return '(%s * 16 ^ %d + run5 %d)' % ('0x' + prefix, k, k)

L = []
L.append('namespace ' + NAME)
L.append('def run5 : Nat → Nat')
L.append('  | 0 => 0')
L.append('  | k + 1 => run5 k * 16 + 5')
if MODE == 'b93':
    L.append('def d93 (c : Char) : Nat := if c.toNat <= 91 then c.toNat - 32 else c.toNat - 33')
    L.append('def dec93 (s : String) : Nat :=')
    L.append('  s.toList.foldl (fun (acc : Nat) c => acc * 93 + d93 c) 0')
    chunks = []
    for P in blocks:
        chunks.append('[' + ','.join('dec93 "%s"' % b93(int(c, 16)) for c in P['chunks']) + ']')
    L.append('def DS : List (List Nat) := [' + ','.join(chunks) + ']')
else:
    chunks = []
    for P in blocks:
        chunks.append('[' + ','.join('0x' + c for c in P['chunks']) + ']')
    L.append('def DS : List (List Nat) := [' + ','.join(chunks) + ']')
L.append('def PEOFFS : List Nat := [' + ','.join(str(P['pe'] - P['start']) for P in blocks) + ']')
L.append('def MES : List Nat := [' + ','.join(me_expr(P) for P in blocks) + ']')
L.append('def FUELS : List Nat := [' + ','.join(str(P['fuel']) for P in blocks) + ']')
L.append('end ' + NAME)
src = chr(10).join(L) + chr(10)
open(OUT, 'w', encoding='utf-8').write(src)
print('%s: blocks %d..%d mode=%s bytes=%d (%.1f KB) limit=1048576 margin=%d'
      % (OUT, B0, B0 + NB - 1, MODE, len(src.encode()), len(src.encode()) / 1024,
         1048576 - len(src.encode())))
