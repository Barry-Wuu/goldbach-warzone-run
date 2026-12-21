# -*- coding: utf-8 -*-
"""生成紧凑布局 solution（hex 字面量，无内核解码器）——ext6 框架版。

使用 p2m_tpl_ext6.lean（PR 池 124200#、fOK 上限 15425888400 = 124201^2 - 1，
阶乘层到 352!），可覆盖 q-1 含 > 1.5e10 素因子的偶数 —— ext2/ext3/ext4 在
这类块上会留下覆盖洞（grp05 的 5 个洞实测最小 fr 为 3.9e9 / 4.2e9 / 6.2e9 /
1.14e10 / 1.54e10）。

ext6 的 PR 字面量比 ext4 大 7.9 KB；**20 块必须配合 P2M_IMPORT_FRAMEWORK
（框架作为平台 Definition，solution 只内联参数）才塞得进 1 MB 上限**。

块数由环境变量 P2M_NB 决定（默认 20），模板由 P2M_TPL 决定。

布局：d13 + a1 + k2 + R23 + k*(f15 + e4)
  base 39 bit，pair 19 bit
"""
import json, os, sys

WD = os.path.dirname(os.path.abspath(__file__)) + '/'
B0 = int(sys.argv[1]) if len(sys.argv) > 1 else 52905000
NB = int(os.environ.get('P2M_NB', '20'))
TPL = os.environ.get('P2M_TPL', 'p2m_tpl_ext6.lean')
# 可选：把 RSFrame framework 抽成平台 Definition，solution 只留一行 import + 参数，
# 省 50+ KB（解决宽池 20 块贴 1MB 上限的问题）。默认空=内联 framework，行为不变。
# 已验证：import Definitions.Def_RSFrame_grp14_lib_v2 + RSData 在 grp14 测试节点 ACCEPTED。
# 平台侧只保留**一份**共享框架定义 RSFrame_lib（最宽的一档：素数池 124200#、
# fOK 上限 15425888400）。定义不进证明体的 1 MB 预算，所以「最宽」对所有战区都是
# 最优解：各档位（ext2/ext3/ext4/ext5）生成的证书在 RSFrame_lib 的层级下同样成立
# （层级是超集：2!/8!/80!/177!/205!/278!/337!/352!，然后 PR）。
# 想走旧的内联框架（占 50+ KB）时把 P2M_IMPORT_FRAMEWORK 设成 inline。
_RAW_FW = os.environ.get('P2M_IMPORT_FRAMEWORK', '')
IMPORT_FW = ('' if _RAW_FW.strip().lower() in ('inline', 'none', 'off')
             else (_RAW_FW.strip() or 'RSFrame_lib'))
# 可选：把每个 Me 掩码的**尾部连续 5 游程**压成 run5 递归表达式，省 ~20.9 KB/20 块。
# 掩码十六进制位只取 {0,1,4,5}（每 2bit = 00/01/10/11），Me 的尾部是长游程 '5'，
# 写成 `0x<prefix> * 16^k + run5 k`（run5 k = 十六进制 k 个 5 的 Nat）。
# 默认 off 保持裸 hex 字面量（行为不变）；P2M_RUN5=1 时开启。
RUN5 = os.environ.get('P2M_RUN5', '').strip().lower() in ('1', 'true', 'on', 'yes')


def strip_comments(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith('/-', i):
            j = text.find('-/', i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith('--', i):
            j = text.find('\n', i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return ''.join(out)


src = open(WD + TPL, encoding='utf-8').read()
L = strip_comments(src).split('\n')
L = [l.rstrip() for l in L if l.strip()]
end_rs = next(i for i, l in enumerate(L) if l.strip() == 'end RSFrame')
framework = '\n'.join(L[:end_rs + 1])

old_pairs = '''def pairs : ℕ → ℕ → List (ℕ × ℕ)
  | 0, _ => []
  | k + 1, G => (Nat.land G 8388607, Nat.land (Nat.shiftRight G 23) 31) ::
      pairs k (Nat.shiftRight G 28)'''
new_pairs = '''def pairs : ℕ → ℕ → List (ℕ × ℕ)
  | 0, _ => []
  | k + 1, G => (Nat.land G 32767, Nat.land (Nat.shiftRight G 15) 15) ::
      pairs k (Nat.shiftRight G 19)'''
assert old_pairs in framework
framework = framework.replace(old_pairs, new_pairs, 1)

old_seg = '''      (stepOK start pos M (Nat.land G 16383) (Nat.sub (Nat.add pos (Nat.land G 16383)) 3)
          (Nat.add 2 (Nat.land (Nat.shiftRight G 14) 1)) (Nat.land (Nat.shiftRight G 17) 8388607)
          (pairs (Nat.land (Nat.shiftRight G 15) 3) (Nat.shiftRight G 40)) &&
        seg start pe Me (Nat.add pos (Nat.land G 16383))
          (Nat.lor (Nat.shiftRight M (Nat.land G 16383)) SPM3)
          (Nat.shiftRight (Nat.shiftRight G 40) (Nat.mul 28 (Nat.land (Nat.shiftRight G 15) 3)) :: l) f)'''
new_seg = '''      (stepOK start pos M (Nat.land G 8191) (Nat.sub (Nat.add pos (Nat.land G 8191)) 3)
          (Nat.add 2 (Nat.land (Nat.shiftRight G 13) 1)) (Nat.land (Nat.shiftRight G 16) 8388607)
          (pairs (Nat.land (Nat.shiftRight G 14) 3) (Nat.shiftRight G 39)) &&
        seg start pe Me (Nat.add pos (Nat.land G 8191))
          (Nat.lor (Nat.shiftRight M (Nat.land G 8191)) SPM3)
          (Nat.shiftRight (Nat.shiftRight G 39) (Nat.mul 19 (Nat.land (Nat.shiftRight G 14) 3)) :: l) f)'''
assert old_seg in framework
framework = framework.replace(old_seg, new_seg, 1)
framework = framework.replace(
    'set_option autoImplicit false',
    'set_option autoImplicit false\nset_option maxHeartbeats 80000000\n'
    'set_option maxRecDepth 1000000', 1)

blocks = [json.load(open(WD + 'p2m_block_%d_packed.json' % B, encoding='utf-8'))
          for B in range(B0, B0 + NB)]

out = ['namespace RSData']
# RSData 布局：def 全部放一块（run5 → blockOK → D0..Dn-1），
# theorem 全部放一块（blockOK_cov → B0..Bn-1 → cov），全文不留空行。
# Lean 只要求「先定义后引用」，这个顺序满足全部依赖；去空行纯省字节。
if RUN5:
    # run5 是结构递归（k+1 上的 Nat 递归），kernel 在 decide 时逐层展开：
    # run5 0 = 0, run5 (k+1) = run5 k * 16 + 5，即十六进制 k 个 '5' 的 Nat。
    out += [
        'def run5 : Nat → Nat',
        '  | 0 => 0',
        '  | k + 1 => run5 k * 16 + 5',
    ]
# S/F 合并（在 RSData 里本地定义，不依赖框架版本）：seg 步进检查 + finOK 终检
# 打包成一个 blockOK 定义，start/pe/Me 等大字面量每块只写一遍（每份证明体
# 多付 ~450B 的定义行，换来 20 块 × ~1.65KB 的重复字面量，净省 ~32KB）。
#
# 2026-12-21 进一步压缩（平台冒烟验证后启用）：blockOK/blockOK_cov 只传**块号 b**
# （8 位），内部派生 start = b*1000000、pos0 = start-8192、fin = start+1000000、
# pe = start+peOff。inv_init 的两个算术侧条件（pos0 ≤ start、pos0 偶）在
# blockOK_cov 内部用 by omega 符号证（1e6 恒偶 − 8192 偶），调用处不再出现
# 14 位大字面量和 (by norm_num)。
out += [
    'def blockOK (b peOff Me fuel : Nat) (d : List Nat) : Bool :=',
    '  RSFrame.seg (b * 1000000) (b * 1000000 + peOff) Me (b * 1000000 - 8192) 0 d fuel &&',
    '    RSFrame.finOK (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me',
]
for i, P in enumerate(blocks):
    out.append('def D%d : List Nat := [%s]' % (i, ','.join('0x' + c for c in P['chunks'])))
# ---- theorem 块 ----
out += [
    'theorem blockOK_cov (b peOff Me fuel : Nat) (d : List Nat)',
    '    (h : blockOK b peOff Me fuel d = true) :',
    '    ∀ n, b * 1000000 ≤ n → n < b * 1000000 + 1000000 → n % 2 = 0 → RSFrame.Cov n := by',
    '  simp only [blockOK, Bool.and_eq_true] at h',
    '  have hI : RSFrame.Inv (b * 1000000) (b * 1000000 - 8192) 0 :=',
    '    RSFrame.inv_init _ _ (by omega) (by omega)',
    '  exact RSFrame.fin_sound (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me h.2',
    '    (RSFrame.seg_sound (b * 1000000) (b * 1000000 + peOff) Me fuel (b * 1000000 - 8192) 0 d h.1 hI)',
]
for i, P in enumerate(blocks):
    start, end, pe, pos0 = P['start'], P['end'], P['pe'], P['pos0']
    Me, fuel = P['finalM'], P['fuel']
    b0 = start // 1000000
    peOff = pe - start
    if RUN5:
        # Me 掩码的 hex 位只取 {0,1,4,5}；尾部是连续 '5' 游程（>800 位），
        # 拆成 0x<prefix> * 16^k + run5 k，让 kernel 求值（表达式恒等于裸 hex）。
        mx = Me[2:]            # 去掉 '0x'
        k = len(mx) - len(mx.rstrip('5'))
        prefix = mx[:len(mx) - k]
        me_expr = '(%s * 16 ^ %d + run5 %d)' % ('0x' + prefix, k, k)
    else:
        me_expr = Me
    out.append('theorem B%d : blockOK %d %d %s %d D%d = true := by decide +kernel'
               % (i, b0, peOff, me_expr, fuel, i))

out.append('theorem cov : ∀ n, ' + str(B0 * 1000000) + ' ≤ n → n < ' + str((B0 + NB) * 1000000) + ' → n % 2 = 0 → RSFrame.Cov n := by')
out.append('  intro n hn1 hn2 hn3')
# 去点扁平（平台实测 ACCEPTED）：by_cases 链去掉 bullet ·，全部 2 空格同级。
# Lean tactic 默认应用到第一个目标，exact 逐个消耗目标：每个 by_cases 把 else
# 分支分成两个，紧接的 exact 解决 then 分支，下一个 by_cases 继续处理剩余 else
# 分支。目标数刚好平衡（N 个 by_cases + N 个 exact → 0 剩余），无需 bullet。
# 注意：不能写成「· by_cases + · exact 同级」——那样 hbN 的 pos/neg 无法归属，
# 会 CE（unsolved goals + No goals to be solved）。已用平台测试 theorem 验证。
for i, P in enumerate(blocks):
    start, end, pe, pos0 = P['start'], P['end'], P['pe'], P['pos0']
    # hI/hS/fin 三行合一：inv_init 用**具体字面量**（start/pos0 取自块数据），
    # norm_num 才能对已赋值的 Nat 求值（_ 是 metavar，norm_num 无法处理，会 SORRY）。
    fin = ('exact blockOK_cov _ _ _ _ _ B%d'
           ' n (by omega) (by omega) hn3' % (i,))
    if i < NB - 1:
        out.append('  by_cases hb%d : n < %d' % (i, end))
    out.append('  ' + fin)
out.append('end RSData')

STMT = """(b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
        n = p + q""" % (B0, B0 + NB)
out.append('theorem solution %s := by' % STMT)
out.append('  exact RSFrame.block_of_cov %d %d RSData.cov b hb hlo hhi' % (B0, B0 + NB))

if IMPORT_FW:
    # framework 已作为 Definition 发布；solution 只 import 它 + 内联 RSData 参数。
    # 注意：该 Definition 必须是用本脚本替换逻辑（15-bit pairs/seg）生成的那版，
    # 否则 seg 签名与 S_i 参数不匹配会 CE。
    body = 'import Definitions.Def_' + IMPORT_FW + chr(10) + chr(10).join(out)
else:
    body = framework + chr(10) + chr(10).join(out)
# 自检：命题里的 /\ 必须是「反斜杠 + 换行」，
# 否则 Python 里 '\' + 换行 会被当成续行，Lean 命题会被拼成一行而 CE。
assert 'Nat.Prime) p /' + chr(92) + chr(10) in body, 'statement /\\ broken'
assert '20000000) q /' + chr(92) + chr(10) in body, 'statement /\\ broken'
path = WD + 'p2m_sol_chunk_%d.lean' % B0
open(path, 'w', encoding='utf-8').write(body)
nb = len(body.encode('utf-8'))
print('wrote', path)
print('template %s | chars %d | bytes %d (%.1f KB) | %s'
      % (TPL, len(body), nb, nb / 1024, 'OK' if nb <= 1048576 else 'OVER by %d' % (nb - 1048576)))
