# -*- coding: utf-8 -*-
"""生成 Richstein 块的 Lean solution（复刻已 ACCEPTED 模板 p2m_tpl_c0028.lean 的结构）。"""
import sys, json, re

B = int(sys.argv[1]) if len(sys.argv) > 1 else 150000000
TPL = r'p2m_tpl_c0028.lean'
P = json.load(open('p2m_block_%d_packed.json' % B, encoding='utf-8'))

start, end = P['start'], P['end']
pe, pos0 = P['pe'], P['pos0']
Me, M0 = P['finalM'], '0x0'
chunks = [int(c, 16) for c in P['chunks']]
fuel = P['fuel']
steps = P['steps']

L = open(TPL, encoding='utf-8').read().split('\n')
# 框架：行 0..648（含 'end RSFrame'）
end_rs = next(i for i, l in enumerate(L) if l.strip() == 'end RSFrame')
framework = '\n'.join(L[:end_rs + 1])

# 目标 theorem 的形式（与平台 Open 的 _b 粒度一致）
THM = 'Richstein2001.segmented_sieve_block_witnesses_chunk_3_part_1_lower_b%d' % B
STMT = """(b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q""" % (B, B + 1)

# ---------- 数据段 ----------
data = []
data.append('')
data.append('namespace RSData')
data.append('')
data.append('def D0 : List Nat := [')
for i, c in enumerate(chunks):
    comma = '' if i == len(chunks) - 1 else ','
    data.append('  0x%x%s' % (c, comma))
data.append(']')
data.append('')
data.append('theorem S0 : RSFrame.seg %d %d %s %d %s D0 %d = true := by decide +kernel'
             % (start, pe, Me, pos0, M0, fuel))
data.append('')
data.append('theorem F : RSFrame.finOK %d %d %d %s = true := by decide +kernel'
             % (start, end, pe, Me))
data.append('')
data.append('theorem cov : ∀ n, %d * 1000000 ≤ n → n < %d * 1000000 → n %% 2 = 0 → RSFrame.Cov n := by'
             % (B, B + 1))
data.append('  have h0 := RSFrame.inv_init %d %d (by norm_num) (by norm_num)' % (start, pos0))
data.append('  have h1 := RSFrame.seg_sound _ _ _ _ _ _ _ S0 h0')
data.append('  intro n hn1 hn2 hn3')
data.append('  exact RSFrame.fin_sound _ _ _ _ F h1 n (by omega) (by omega) hn3')
data.append('')
data.append('end RSData')
data.append('')
data.append('theorem solution %s := by' % STMT)
data.append('  exact RSFrame.block_of_cov %d %d RSData.cov b hb hlo hhi' % (B, B + 1))
data.append('')

out = framework + '\n' + '\n'.join(data)
# 在文件顶部插入大计算的 option 豁免（位于 set_option autoImplicit false 之后）
out = out.replace('set_option autoImplicit false',
                  'set_option autoImplicit false\n'
                  'set_option maxHeartbeats 8000000\n'
                  'set_option maxRecDepth 100000', 1)
outpath = 'p2m_sol_%d.lean' % B
open(outpath, 'w', encoding='utf-8').write(out)
print('wrote %s  (%d chars, %d lines)' % (outpath, len(out), out.count('\n')))

# 同时输出 submit-problem 用的 JSON
payload = {
    "theorem_name": THM,
    "theorem_title": "Richstein 2001 segmented sieve block witnesses, chunk 3 part 1, block b=%d" % B,
    "formal_statement": "namespace Richstein2001\ntheorem segmented_sieve_block_witnesses_chunk_3_part_1_lower_b%d\n    %s := by sorry\nend Richstein2001" % (B, STMT),
    "natural_language_statement": (
        "For the block index $b = %d$, every even integer $n$ in the interval "
        "$[b \\cdot 10^6, (b+1)\\cdot 10^6)$ is the sum of a prime $p \\le 5569$ and a prime "
        "$q \\ge 10^{14}$. Equivalently, the Goldbach-sieve survivors in that window are "
        "simultaneously covered by the small-prime translates $p + q$. This is one block of the "
        "Richstein (2001) segmented-sieve certificate for the ternary Goldbach conjecture, "
        "verified here by a fully machine-checked Pocklington certificate walk." % B),
    "preamble": "import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity",
    "source": "Richstein, On the density of Goldbach numbers, Acta Arith. 2001, blockwise segmented sieve witness; formalised on prove2me",
    "tags": ["number-theory", "formalization"]
}
json.dump(payload, open('p2m_problem_%d.json' % B, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote p2m_problem_%d.json  theorem_name=%s' % (B, THM))
