# -*- coding: utf-8 -*-
"""端到端自检：直接从生成的 .lean 文件里解析 D0/S0/F，再用位级模拟器重放。

这是提交前的最后一道闸：确保「Lean 文件里真正写着的那个数」与证书一致。
（历史教训：packed json 用 str(c) 存十进制、emit 用 int(c,16) 读，
  导致 Lean 里是垃圾数据、seg=false、平台 CE。）
"""
import sys, re, os
sys.path.insert(0, r'.')
import p2m_seg_sim
p2m_seg_sim._init_primorial()
from p2m_seg_sim import seg, EV

B = int(sys.argv[1]) if len(sys.argv) > 1 else 150000000
PATH = r'p2m_sol_%d.lean' % B

src = open(PATH, encoding='utf-8').read()
L = src.split('\n')

# 1. 解析 namespace RSData 里的 def D0 : List Nat := [ ... ]
i = next(i for i, l in enumerate(L) if re.match(r'\s*def D0\s*:\s*List Nat\s*:=\s*\[', l))
body = ''
j = i
while ']' not in body:
    body += L[j] + '\n'
    j += 1
body = body[:body.rindex(']') + 1]
chunks = [int(v, 16) for v in re.findall(r'0x[0-9a-fA-F]+', body)]
print('parsed D0: %d chunks' % len(chunks))

# 2. 解析 theorem S0 / F 的实参
def grab(name):
    ln = next(l for l in L if re.match(r'\s*theorem %s\s*:' % name, l))
    return ln
s0 = grab('S0')
m = re.search(r'RSFrame\.seg\s+(\d+)\s+(\d+)\s+(0x[0-9a-fA-F]+)\s+(\d+)\s+(0x[0-9a-fA-F]+)\s+D0\s+(\d+)', s0)
start, pe, Me, pos, M0, fuel = (int(m.group(1)), int(m.group(2)), int(m.group(3), 16),
                               int(m.group(4)), int(m.group(5), 16), int(m.group(6)))
print('S0: start=%d pe=%d pos=%d fuel=%d Me bits=%d' % (start, pe, pos, fuel, Me.bit_length()))

fl = grab('F')
m2 = re.search(r'RSFrame\.finOK\s+(\d+)\s+(\d+)\s+(\d+)\s+(0x[0-9a-fA-F]+)', fl)
fstart, fend, fpos, fM = (int(m2.group(1)), int(m2.group(2)), int(m2.group(3)), int(m2.group(4), 16))
print('F : finOK start=%d fin=%d pos=%d' % (fstart, fend, fpos))

# 3. 重放 seg
res = seg(start, pe, Me, pos, M0, chunks, fuel)
ok = res[0]
print('seg ok=%s  finalpos=%d  Mbits=%d  steps=%d' % (ok, res[1], res[2].bit_length(), res[3]))
if not ok:
    print('FAIL detail:', res[4] if len(res) > 4 else '')
    sys.exit(1)
assert res[1] == pe, (res[1], pe)
assert res[2] == Me, 'final M mismatch'

# 4. finOK
d_fin = fend - fpos
lo = fstart - fpos if fstart >= fpos else 0
em = ((EV % (1 << d_fin)) >> lo) << lo
finok = (fM & em) == em
print('finOK gap=%d ok=%s' % (d_fin, finok))
assert finok

# 5. 记录条数 / 步数统计
nrec = 0
ds = []
for c in chunks:
    G = c
    while G > 1:
        d = G & 16383; k = (G >> 15) & 3
        ds.append(d); nrec += 1
        G >>= (40 + 28 * k)
print('records=%d  d: min %d max %d avg %.1f sum %d (block len %d)'
      % (nrec, min(ds), max(ds), sum(ds) / len(ds), sum(ds), fend - fstart))
print('file bytes=%d  lines=%d' % (len(src), len(L)))
print('ALL CHECKS PASSED')
