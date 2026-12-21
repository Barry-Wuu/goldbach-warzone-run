# -*- coding: utf-8 -*-
"""生成紧凑布局 solution（hex 字面量）——索引式：块数据进列表 + 算术块号定位。

相对 emit_cover20_tight_ext6.py（blockOK 复用式）的差别：

1. 每块的 hex 数据 / peOff / Me / fuel 不再各写成一条带大字的定理，而是收进
   4 个列表（DS / PEOFFS / MES / FUELS）。Me 字面量每块 ~1.4 KB，20 份重复
   就是 ~28 KB —— 列表化后每块只留一条 theorem B{i} : blkOK i = true（~30 B）。
2. cov 证明不再写 20 路 by_cases 分派，而是用算术块号
   i = (n - LO) / 10^6 一次定位，再调一条通用引理（一条 exact）。
   前提：所有块的区间等长（end - start = 10^6，实测成立）。

P2M_DISPATCH=index（默认）| bycases 选分派方式；P2M_TPL / P2M_NB /
P2M_IMPORT_FRAMEWORK（inline 可回退内联框架）/ P2M_RUN5 与 ext6 同义。
"""
import json, os, sys

WD = os.path.dirname(os.path.abspath(__file__)) + '/'
B0 = int(sys.argv[1]) if len(sys.argv) > 1 else 52905000
NB = int(os.environ.get('P2M_NB', '20'))
TPL = os.environ.get('P2M_TPL', 'p2m_tpl_ext6.lean')
DISPATCH = os.environ.get('P2M_DISPATCH', 'index').strip().lower()
RAW_FW = os.environ.get('P2M_IMPORT_FRAMEWORK', '')
IMPORT_FW = ('' if RAW_FW.strip().lower() in ('inline', 'none', 'off')
             else (RAW_FW.strip() or 'RSFrame_lib'))
RUN5 = os.environ.get('P2M_RUN5', '').strip().lower() in ('1', 'true', 'on', 'yes')
# 「一百万」这个数在证明体里到处出现，统一收敛成一个单字母常量（默认 C := 10^6）。
# 空串 = 退回裸字面量 1000000。
MC = os.environ.get('P2M_MILLION_CONST', 'C').strip()
# 常量的写法：abbrev（elaboration 期展开 -> omega 看到的是字面量，线性可算）
# 还是 def（不展开 -> omega 里 b*C 是非线性，证不出）。默认 abbrev。
MC_KIND = os.environ.get('P2M_MILLION_KIND', 'abbrev').strip().lower()
# 解法陈述（theorem solution）是否也用常量；命题的 formal_statement 通常写的是
# 字面量，平台按 defeq 比对，实测可接受 —— 但留开关方便回退。
C_IN_STMT = os.environ.get('P2M_C_IN_STMT', '1').strip().lower() not in ('0', 'no', 'off')
assert DISPATCH in ('index', 'bycases')


def strip_comments(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith('/-', i):
            j = text.find('-/', i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith('--', i):
            j = text.find(chr(10), i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return ''.join(out)


src = open(WD + TPL, encoding='utf-8').read()
L = strip_comments(src).split(chr(10))
L = [l.rstrip() for l in L if l.strip()]
end_rs = next(i for i, l in enumerate(L) if l.strip() == 'end RSFrame')
framework = chr(10).join(L[:end_rs + 1])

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
    'set_option autoImplicit false' + chr(10) + 'set_option maxHeartbeats 80000000' + chr(10) +
    'set_option maxRecDepth 1000000', 1)

blocks = [json.load(open(WD + 'p2m_block_%d_packed.json' % B, encoding='utf-8'))
          for B in range(B0, B0 + NB)]
LO = B0 * 1000000
HI = (B0 + NB) * 1000000
UNIT = MC if MC else '1000000'


def scale(k):
    """k 个块 -> n 区间的左端表达式：'52129440 * C'（比 14 位字面量干净）。"""
    return ('%d * %s' % (k, MC)) if MC else str(k * 1000000)


def me_expr(P):
    Me = P['finalM']
    if not RUN5:
        return Me
    mx = Me[2:]
    k = len(mx) - len(mx.rstrip('5'))
    prefix = mx[:len(mx) - k]
    return '(%s * 16 ^ %d + run5 %d)' % ('0x' + prefix, k, k)


out = []
if MC:
    # C 放在 namespace 之外：RSData 里的定义和顶层的 theorem solution 都能看到它。
    # abbrev / def 都行：真正让 omega 线性的是下面的 C_eq（见各处 simp only [C_eq]）。
    out.append('%s %s : Nat := 10 ^ 6' % ('abbrev' if MC_KIND == 'abbrev' else 'def', MC))
    # omega 只认线性表达式：b * C 是非线性（乘了个不透明原子），
    # 所以给它一条 C = 10^6 的数值事实，用 simp only [C_eq] 把 C 摊平成字面量。
    out.append('theorem C_eq : %s = @@M@@ := rfl' % MC)
    # 区间端点同理：块号 * C 摊平成绝对值，omega 的除法偏移量必须是字面量
    # （写成 52129440 * 1000000 这种「两个字面量相乘」会让 omega 递归爆掉）。
    out.append('theorem LO_eq : %d * %s = %d := by decide' % (B0, MC, LO))
    out.append('theorem HI_eq : %d * %s = %d := by decide' % (B0 + NB, MC, HI))
out.append('namespace RSData')
if RUN5:
    out += [
        'def run5 : Nat → Nat',
        '  | 0 => 0',
        '  | k + 1 => run5 k * 16 + 5',
    ]
# ---- 数据列表 ----
out.append('def DS : List (List Nat) := [%s]'
           % ', '.join('[' + ','.join('0x' + c for c in P['chunks']) + ']' for P in blocks))
out.append('def PEOFFS : List Nat := [%s]'
           % ', '.join(str(P['pe'] - P['start']) for P in blocks))
out.append('def MES : List Nat := [%s]' % ', '.join(me_expr(P) for P in blocks))
out.append('def FUELS : List Nat := [%s]' % ', '.join(str(P['fuel']) for P in blocks))
# ---- 通用块检查：blockOK 属于 RSData（**不在**框架里，框架只给 seg/finOK/Cov 等）----
out += [
    'def blockOK (b peOff Me fuel : Nat) (d : List Nat) : Bool :=',
    '  RSFrame.seg (b * 1000000) (b * 1000000 + peOff) Me (b * 1000000 - 8192) 0 d fuel &&',
    '    RSFrame.finOK (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me',
]
out.append('def blkOK (i : Nat) : Bool :=')
out.append('  blockOK (%d + i) (PEOFFS.getD i 0) (MES.getD i 0) (FUELS.getD i 0) (DS.getD i [])' % B0)
# ---- 通用声性引理：策略只写一份 ----
out += [
    'theorem blockOK_cov (b peOff Me fuel : Nat) (d : List Nat)',
    '    (h : blockOK b peOff Me fuel d = true) :',
    '    ∀ n, b * 1000000 ≤ n → n < b * 1000000 + 1000000 → n % 2 = 0 → RSFrame.Cov n := by',
    '  simp only [blockOK, Bool.and_eq_true] at h',
    ('  -- omega 只认线性表达式：先把 C 摊平成数值（C_eq 在文件头）' if MC else ''),
    '  have hI : RSFrame.Inv (b * 1000000) (b * 1000000 - 8192) 0 := by',
    '    simp only [C_eq]',
    '    exact RSFrame.inv_init _ _ (by omega) (by omega)',
    '  exact RSFrame.fin_sound (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me h.2',
    '    (RSFrame.seg_sound (b * 1000000) (b * 1000000 + peOff) Me fuel (b * 1000000 - 8192) 0 d h.1 hI)',
]
if DISPATCH == 'index':
    # 算术块号 + 一次定位：20 路分派 -> 1 条 exact
    # 逐块核验仍是 20 条**轻量** goal（各 1 次 decide +kernel）；
    # 选哪一条靠 interval_cases 展开 20 个 case + simp 用对应定理闭合。
    # （把 20 块合进**一条** decide +kernel 会把平台 REPL 拖爆，实测 ERROR）
    for i in range(NB):
        out.append('theorem B%d : blkOK %d = true := by decide +kernel' % (i, i))
    out.append('theorem cov : ∀ n, %s ≤ n → n < %s → n %% 2 = 0 → RSFrame.Cov n := by'
               % (scale(B0), scale(B0 + NB)))
    out.append('  intro n hn1 hn2 hn3')
    # 假设先摊平成绝对值：omega 的除法偏移量必须是字面量
    out.append("  have hn1' : %d ≤ n := by simpa only [LO_eq] using hn1" % LO)
    out.append("  have hn2' : n < %d := by simpa only [HI_eq] using hn2" % HI)
    # 把 C 形式的旧假设清掉：omega 看到 52129440 * C 这种「变量乘不透明原子」
    # 的非线性乘积会递归爆掉，只留摊平后的数值假设。
    out.append('  clear hn1 hn2')
    # let 的除数保持**数值**：simp 不会展开 let 里的 C，omega 也就看不到它；
    # 而下面两个目标里显式写 C 是可以的（simp only [C_eq] 会在 omega 前摊平）。
    out.append('  let i : Nat := (n - %d) / @@M@@' % LO)
    out.append('  have hi : i < %d := by omega' % NB)
    out.append('  have hb1 : (%d + i) * %s ≤ n := by simp only [C_eq]; omega' % (B0, MC))
    out.append('  have hb2 : n < (%d + i) * %s + %s := by simp only [C_eq]; omega' % (B0, MC, MC))
    out.append('  have hok : blkOK i = true := by')
    out.append('    interval_cases i')
    out.append('    all_goals simp [' + ', '.join('B%d' % i for i in range(NB)) + ']')
    out.append('  exact blockOK_cov (%d + i)' % B0)
    out.append('    (PEOFFS.getD i 0) (MES.getD i 0) (FUELS.getD i 0) (DS.getD i []) hok n hb1 hb2 hn3')
else:
    # 传统 20 路 by_cases 分派（对照 / 回退）：每块一条极短的核验
    for i in range(NB):
        out.append('theorem B%d : blkOK %d = true := by decide +kernel' % (i, i))
    out.append('theorem cov : ∀ n, %s ≤ n → n < %s → n %% 2 = 0 → RSFrame.Cov n := by'
               % (scale(B0), scale(B0 + NB)))
    out.append('  intro n hn1 hn2 hn3')
    for i, P in enumerate(blocks):
        if i < NB - 1:
            out.append('  by_cases hb%d : n < %d' % (i, P['end']))
        out.append('  exact blockOK_cov (%d + %d) (PEOFFS.getD %d 0) (MES.getD %d 0) (FUELS.getD %d 0) (DS.getD %d [])' % (B0, i, i, i, i, i))
        out.append('    B%d n (by omega) (by omega) hn3' % i)
out.append('end RSData')
rsdata_end = len(out)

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
out.append('')

if MC:
    # 把我们自己写的行里的 1000000 统一换成常量。
    # **DS / MES 两行是 hex 数据**，里面可能恰好出现 "1000000" 这串字符，
    # 绝不能碰；所以逐行白名单替换，不做整文件文本替换。
    out = [(l if l.startswith(('def DS :', 'def MES :'))
            else (l.replace('1000000', MC) if (C_IN_STMT or i < rsdata_end) else l))
           for i, l in enumerate(out)]
    # @@M@@ 是「这个数本身」的占位：omega 需要看到字面量，不能被换成 C
    out = [l.replace('@@M@@', '1000000') for l in out]

if IMPORT_FW:
    # import 形态下 set_option 必须**写在 solution 自己身上**：框架里的 set_option
    # 属于 Definition 文件，不作用于导入方。index 形态用 interval_cases 展开
    # 20 个 case，默认 heartbeat 可能不够，抬一下。
    body = ('import Definitions.Def_' + IMPORT_FW + chr(10)
            + ('import Mathlib.Tactic.IntervalCases' + chr(10) if DISPATCH == 'index' else '')
            + 'set_option maxHeartbeats 80000000' + chr(10)
            + 'set_option maxRecDepth 1000000' + chr(10)
            + chr(10).join(out))
else:
    body = framework + chr(10) + chr(10).join(out)
assert 'Nat.Prime) p /' + chr(92) + chr(10) in body, 'statement broken'
assert '20000000) q /' + chr(92) + chr(10) in body, 'statement broken'
# 输出名必须与 CI 约定一致：p2m_chunk_pipeline_fast.py 读 p2m_sol_chunk_<B0>.lean
path = WD + 'p2m_sol_chunk_%d.lean' % B0
open(path, 'w', encoding='utf-8').write(body)
nb = len(body.encode('utf-8'))
print('wrote', path)
print('dispatch=%s template=%s | chars %d | bytes %d (%.1f KB) | %s'
      % (DISPATCH, TPL, len(body), nb, nb / 1024, 'OK' if nb <= 1048576 else 'OVER by %d' % (nb - 1048576)))
