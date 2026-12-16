# -*- coding: utf-8 -*-
"""把 block 的 walk 结果打包 -> 位级回归验证 -> 生成 Lean solution。"""
import sys, json, time, importlib
sys.path.insert(0, r'.')
import p2m_gen; importlib.reload(p2m_gen)
from p2m_gen import pack_records
import p2m_seg_sim; importlib.reload(p2m_seg_sim)
p2m_seg_sim._init_primorial()
from p2m_seg_sim import seg, EV

B = int(sys.argv[1]) if len(sys.argv) > 1 else 150000000
D = json.load(open('p2m_block_%d_walk.json' % B, encoding='utf-8'))
start, end = D['start'], D['end']
recs = [tuple(x) for x in D['recs']]
certs = {int(k): v for k, v in D['certs'].items()}
print('block %d: %d recs' % (B, len(recs)))

pos0 = start - 8192
chunks = pack_records(recs, certs)
print('  chunks %d  total bits %d  (~%.1f KB)' % (len(chunks), sum(c.bit_length() for c in chunks),
                                                 sum(c.bit_length() for c in chunks) / 8 / 1024))

# ---- 位级回归：重放 seg ----
fuel = len(recs) + len(chunks) + 5
finalM = int(D['finalM'], 16)
pe = D['finalpos']
res = seg(start, pe, finalM, pos0, 0, chunks, fuel)
ok = res[0]
print('  seg ok=%s finalpos=%d Mbits=%d steps=%d' % (ok, res[1], res[2].bit_length(), res[3]))
if not ok:
    print('  detail:', res[4] if len(res) > 4 else '')
    sys.exit(1)
assert res[1] == pe, (res[1], pe)
assert res[2] == finalM

# ---- finOK：覆盖 [pe, end) ----
d_fin = end - pe
lo = start - pe if start >= pe else 0
em = ((EV % (1 << d_fin)) >> lo) << lo
finok = (finalM & em) == em
print('  finOK gap=%d ok=%s' % (d_fin, finok))
if not finok:
    sys.exit(1)

json.dump({'B': B, 'start': start, 'end': end, 'pe': pe,
           'pos0': pos0, 'chunks': ['%x' % c for c in chunks],
           'finalM': hex(finalM), 'fuel': fuel, 'steps': len(recs)},
          open('p2m_block_%d_packed.json' % B, 'w'))
# 注意：chunks 必须存十六进制（emit 端用 int(c,16) 读）；曾用 str(c) 存十进制，
# 导致 emit 把十进制数字串当十六进制解析 -> Lean 里数据全错 -> seg=false -> CE。
print('  saved packed json')
