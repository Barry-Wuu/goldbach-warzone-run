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
# RUN5：把每个 Me 掩码尾部的连续 '5' 游程压成 run5 递归表达式，
# 省 ~1.05 KB/块（20 块 ~21 KB，2.1%）。平台实测 ACCEPTED，默认开启；
# P2M_RUN5=0 可关掉。
RUN5 = os.environ.get('P2M_RUN5', '1').strip().lower() not in ('0', 'no', 'off')
# 「一百万」在证明体里到处出现，统一收敛成一个单字母常量/函数（默认 C）。
# 空串 = 退回裸字面量 1000000。
MC = os.environ.get('P2M_MILLION_CONST', 'C').strip()
# 两种写法：
#   fn     —— def C (n : Nat) : Nat := n * 1000000，正文写 C b（最短）
#   abbrev —— abbrev C : Nat := 10 ^ 6，正文写 b * C
# omega 只认线性表达式，所以**算术层**必须先摊平：
#   fn 用 simp only [C]（展开 def），abbrev 用 simp only [C_eq]（用等式）。
MC_KIND = os.environ.get('P2M_MILLION_KIND', 'fn').strip().lower()
FN = MC_KIND == 'fn'
BRIDGE = MC if FN else 'C_eq'   # omega 前用来摊平 C 的 simp 引理
# 文本密度：DS 里每个 chunk 是一个大 Nat。原来写成 0x... 十六进制字面量，
# 每个字符只带 4 bit；base93 字符串每字符带 log2(93)=6.54 bit，
# 同样的数据少 39% 的字符。解码器（dec93）写在证明体里，几行就够。
# P2M_TEXT=b93 开启，hex 保持默认（可回退）。
TEXT = os.environ.get('P2M_TEXT', 'hex').strip().lower()
# 数据外置：P2M_DATA=<已发布定义名> 时，块数据从那个 definition 里 import 进来，
# 证明体只留 4 行别名 —— 数据不再占 solution 文件的 1 MB 预算。
DATA = os.environ.get('P2M_DATA', '').strip()
assert TEXT in ('hex', 'b93')
# 93 个可打印 ASCII：0x20..0x7E 去掉 '"'(0x22) 和 '\\'(0x5C)。
ALPHA93 = ''.join(chr(c) for c in range(32, 127) if c not in (34, 92))
assert len(ALPHA93) == 93


def b93(n):
    """Nat -> base93 字符串（高位在前，无前导零）。"""
    if n == 0:
        return ALPHA93[0]
    out = []
    while n:
        n, r = divmod(n, 93)
        out.append(ALPHA93[r])
    return ''.join(reversed(out))


def _atom(x):
    """能当原子用的表达式原样，否则加括号。"""
    return x if x.replace('_', '').isalnum() else '(%s)' % x


def S(x):
    """x 个块 -> n 区间左端。fn: (C x)；abbrev: (x * C)。带括号，
    因为 RSFrame.seg C (b) 会被解析成 ((RSFrame.seg C) (b))。"""
    return ('(C %s)' % _atom(x)) if FN else ('(%s * %s)' % (x, MC))


def S1(x):
    """(x+1) 个块。"""
    return ('(C (%s + 1))' % _atom(x)) if FN else ('(%s * %s + %s)' % (x, MC, MC))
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
    if FN:
        out.append('def %s (n : Nat) : Nat := n * 1000000' % MC)
    else:
        out.append('abbrev %s : Nat := 10 ^ 6' % MC)
        # omega 只认线性表达式：(x) * C 是非线性（乘了个不透明原子），
        # 给他一条 C = 10^6 的等式，用 simp only [C_eq] 摊平成字面量。
        out.append('theorem C_eq : %s = @@M@@ := rfl' % MC)
out.append('namespace RSData')
if RUN5:
    out += [
        'def run5 : Nat → Nat',
        '  | 0 => 0',
        '  | k + 1 => run5 k * 16 + 5',
    ]
# ---- 数据列表 ----
if DATA:
    out += [
        '-- 块数据来自已发布的共享定义（不占 solution 文件预算）。',
        'def DS : List (List Nat) := %s.DS' % DATA,
        'def PEOFFS : List Nat := %s.PEOFFS' % DATA,
        'def MES : List Nat := %s.MES' % DATA,
        'def FUELS : List Nat := %s.FUELS' % DATA,
    ]
elif TEXT == 'b93':
    out += [
        '-- base93 文本编码：把 chunk 的大 Nat 按 93 进制写成可打印 ASCII，',
        '-- 每字符 log2(93) = 6.54 bit（hex 字面量只有 4 bit/字符）。',
        'def d93 (c : Char) : Nat := if c.toNat <= 91 then c.toNat - 32 else c.toNat - 33',
        'def dec93 (s : String) : Nat :=',
        '  s.toList.foldl (fun (acc : Nat) c => acc * 93 + d93 c) 0',
    ]
    out.append('def DS : List (List Nat) := [%s]'
               % ', '.join('[' + ','.join('dec93 "%s"' % b93(int(c, 16))
                                           for c in P['chunks']) + ']' for P in blocks))
else:
    out.append('def DS : List (List Nat) := [%s]'
               % ', '.join('[' + ','.join('0x' + c for c in P['chunks']) + ']' for P in blocks))
if not DATA:
    out.append('def PEOFFS : List Nat := [%s]'
               % ', '.join(str(P['pe'] - P['start']) for P in blocks))
    out.append('def MES : List Nat := [%s]' % ', '.join(me_expr(P) for P in blocks))
    out.append('def FUELS : List Nat := [%s]' % ', '.join(str(P['fuel']) for P in blocks))
# ---- 通用块检查：blockOK 属于 RSData（**不在**框架里，框架只给 seg/finOK/Cov 等）----
out += [
    'def blockOK (b peOff Me fuel : Nat) (d : List Nat) : Bool :=',
    '  RSFrame.seg %s (%s + peOff) Me (%s - 8190) 0 d fuel &&' % (S('b'), S('b'), S('b')),
    '    RSFrame.finOK %s %s (%s + peOff) Me' % (S('b'), S1('b'), S('b')),
]
out.append('def blkOK (i : Nat) : Bool :=')
out.append('  blockOK (%d + i) (PEOFFS.getD i 0) (MES.getD i 0) (FUELS.getD i 0) (DS.getD i [])' % B0)
# ---- 通用声性引理：策略只写一份 ----
out += [
    'theorem blockOK_cov (b peOff Me fuel : Nat) (d : List Nat)',
    '    (h : blockOK b peOff Me fuel d = true) :',
    '    ∀ n, %s ≤ n → n < %s → n %% 2 = 0 → RSFrame.Cov n := by' % (S('b'), S1('b')),
    '  simp only [blockOK, Bool.and_eq_true] at h',
    '  have hI : RSFrame.Inv %s (%s - 8190) 0 := by' % (S('b'), S('b')),
    '    simp only [%s]' % BRIDGE,
    '    exact RSFrame.inv_init _ _ (by omega) (by omega)',
    '  exact RSFrame.fin_sound %s %s (%s + peOff) Me h.2' % (S('b'), S1('b'), S('b')),
    '    (RSFrame.seg_sound %s (%s + peOff) Me fuel (%s - 8190) 0 d h.1 hI)' % (S('b'), S('b'), S('b')),
]
if DISPATCH == 'index':
    # 算术块号 + 一次定位：20 路分派 -> 1 条 exact
    # 逐块核验仍是 20 条**轻量** goal（各 1 次 decide +kernel）；
    # 选哪一条靠 interval_cases 展开 20 个 case + simp 用对应定理闭合。
    # （把 20 块合进**一条** decide +kernel 会把平台 REPL 拖爆，实测 ERROR）
    for i in range(NB):
        out.append('theorem B%d : blkOK %d = true := by decide +kernel' % (i, i))
    # 陈述用**绝对值**：块号 * C 要摊平才给 omega，而摊平要额外的桥接事实，
    # 对压缩体积不利；绝对值 14 位字面量本身不含 1000000，一样干净。
    out.append('theorem cov : ∀ n, %d ≤ n → n < %d → n %% 2 = 0 → RSFrame.Cov n := by'
               % (LO, HI))
    out.append('  intro n hn1 hn2 hn3')
    # let 的除数保持**数值**：simp 不会展开 let 里的 C，omega 也就看不到它；
    # 而下面两个目标里显式写 C 是可以的（simp only [BRIDGE] 会在 omega 前摊平）。
    # 先除后减：`(n - 57140860000000) / 1000000` 要让 omega 扛 14 位字面量的 Nat 减法
    # （会分裂大小情形），改成 `n / 1000000 - 57140860` 后字面量只剩 8 位、没有大数减法。
    # 值不变：n >= LO = B0 * 10^6 时 (n - LO)/10^6 = n/10^6 - B0。
    out.append('  let i : Nat := n / @@M@@ - %d' % (LO // 1000000))
    out.append('  have hi : i < %d := by omega' % NB)
    out.append('  have hb1 : %s ≤ n := by simp only [%s]; omega' % (S('%d + i' % B0), BRIDGE))
    out.append('  have hb2 : n < %s := by simp only [%s]; omega' % (S1('%d + i' % B0), BRIDGE))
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
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 %s)
      (min (4 * 10 ^ 14) (%s - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (%s - 5569)
          (min (4 * 10 ^ 14) (%s - 1)) 20000000) q /\\
          n = p + q""" % (B0, B0 + NB, S('b'), S1('b'), S('b'), S1('b'))
out.append('theorem solution %s := by' % STMT)
out.append('  exact RSFrame.block_of_cov %d %d RSData.cov b hb hlo hhi' % (B0, B0 + NB))
out.append('')

# @@M@@ 是「这个数本身」的占位：omega 需要看到字面量，不能被换成 C。
# （不再做整行/整文件文本替换：框架侧都用 S()/S1() 直接写好了，
#   DS / MES 两行是 hex 数据，里面可能恰好出现 "1000000" 这串字符，绝不能碰。）
out = [l.replace('@@M@@', '1000000') for l in out]

if IMPORT_FW:
    # import 形态下 set_option 必须**写在 solution 自己身上**：框架里的 set_option
    # 属于 Definition 文件，不作用于导入方。index 形态用 interval_cases 展开
    # 20 个 case，默认 heartbeat 可能不够，抬一下。
    body = ('import Definitions.Def_' + IMPORT_FW + chr(10)
            + (('import Definitions.Def_' + DATA + chr(10)) if DATA else '')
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
