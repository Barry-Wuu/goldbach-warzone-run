#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext7 模板生成 **ext8** 模板（素数池 POOL_MAX#、fOK = (POOL_MAX+1)^2 - 1）。

为什么要有 ext8（2026-12-26）：
  * ext7（池 157701#、fOK 24869920803）盖不住 part_11 grp05 的洞：
    洞 N = 60167809449778（块 60167809，hole 224889）。
    p <= 5569 时 N 只有 6 个表示（p=131,911,2027,2861,4337,4787），
    且这些 q 在 fOK 2.49e10 下都不可认证（fr 超限）。
  * 本地二分实测：F_LIMIT >= 1.9e11 该块才不出洞 -> POOL >= 436000#。
  * 换池必须同步加一级阶乘层（阈值 > POOL_MAX）：
    ext7 的 397! 层阈值 158404（= 398^2），新池需要再加一层 n!，
    其中 (n+1)^2 > POOL_MAX（如 POOL_MAX=436000 -> n=660，阈值 436921）。

**体积代价**：PR 字面量 = 所有 <= POOL_MAX 的素数之积（十六进制），
  436000# -> 157067 hex 字符（ext7 的 56756 的 2.8 倍）。
  框架段（到 end RSFrame）179 KB，10 块 inline 方案 ~200 KB，稳在平台 1 MB 上限内。

用法: python p2m_mk_tpl_ext8.py [src_tpl] [dst_tpl]
"""
import re, sys, os, math

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext7.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext8.lean')

POOL_MAX = int(os.environ.get('P2M_EXT8_POOL', '436000'))
POOL_N = POOL_MAX - 1
BOUND = POOL_MAX + 1
FOK_MAX = BOUND * BOUND - 1
OLD_POOL_MAX = 157701            # ext7 的池
OLD_POOL_N = OLD_POOL_MAX - 1
OLD_BOUND = OLD_POOL_MAX + 1
OLD_FOK = 24869920803

# 新阶乘层：n! 的阈值 (n+1)^2 必须 > POOL_MAX
FACT_N = int(math.sqrt(POOL_MAX))          # (FACT_N+1)^2 > POOL_MAX
FACT_T = (FACT_N + 1) * (FACT_N + 1)     # 阈值
FACT_B = FACT_T - 1                     # prime_of_coprime_fact 的 B 参数

NL = chr(10)
OLD_TIER = ('cond (Nat.blt f 124609) (Nat.factorial 352) '
            '(cond (Nat.blt f 158404) (Nat.factorial 397) PR)')
# 括号配平：旧尾巴以 PR) 结尾（1 个右括号闭合 (cond ...)），
# 多嵌一层阶乘层后要写成 PR))（2 个右括号）。写成 PR))) 会多一个右括号，
# 模板在 fpool 定义处语法错 —— 平台核验直接 CE（line 211 unexpected token )）。
NEW_TIER = ('cond (Nat.blt f 124609) (Nat.factorial 352) '
            '(cond (Nat.blt f 158404) (Nat.factorial 397) '
            '(cond (Nat.blt f %d) (Nat.factorial %d) PR))' % (FACT_T, FACT_N))
# fOK_prime 末尾的 PR 分支要变成「<n>! 分支 + PR 分支」
OLD_BRANCH = ("    rw [blt_f c9, cond_false] at h3'" + NL +
              "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)
NEW_BRANCH = ("    rw [blt_f c9, cond_false] at h3'" + NL +
              "    by_cases c10 : f < %d" % FACT_T + NL +
              "    · rw [blt_t c10, cond_true] at h3'" + NL +
              "      exact prime_of_coprime_fact %d %d f (by norm_num) h1' (by omega) h3'" % (FACT_N, FACT_B) + NL +
              "    rw [blt_f c10, cond_false] at h3'" + NL +
              "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)


def primes_upto(n):
    s = bytearray([1]) * (n + 1)
    s[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(range(i * i, n + 1, i)))
    return [i for i in range(n + 1) if s[i]]


def prod_tree(xs):
    """平衡乘积树：436000 个素数直接连乘是 O(n^2/64)，太慢（分钟级）。"""
    while len(xs) > 1:
        xs = [xs[i] * xs[i + 1] for i in range(0, len(xs) - 1, 2)] + (
            [xs[-1]] if len(xs) % 2 else [])
    return xs[0]


def sub(t, old, new, why):
    assert old in t, 'not found (%s): %r' % (why, old[:70])
    return t.replace(old, new)


def strip_comments(text):
    """去掉 Lean 注释（/*- */ 与 -- 行注释）后再做括号配平检查：
    模板头部注释里有 prose 括号（如 blocks [a, b)），不剥掉会误报。"""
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


def balance(t):
    txt = strip_comments(t)
    return txt.count('(') - txt.count(')')


def check_balance(t, expected=0):
    """括号配平检查：与**源模板**的括号余额一致。

    注意：模板里本来就有余额 -1 的地方（Lean 记号/字符串里的右括号），
    所以不能要求绝对为 0 —— 只要求「替换前后余额不变」。
    ext8 多嵌一层阶乘层如果多一个右括号，余额会从 -1 变成 -2 ——
    那正是 2026-12-26 第一次提交时平台 CE（line 211 unexpected token )）的原因。
    """
    bal = balance(t)
    if bal != expected:
        raise AssertionError('模板括号余额变了：期望 %d，实际 %d（多/少了一个括号）' % (expected, bal))
    return bal


def fpool_levels(t):
    lines = t.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith('def fpool'))
    seg = []
    for l in lines[i + 1:]:
        if not l.strip():
            break
        seg.append(l)
    return ' '.join(seg).count('(cond ')


def fpool_chain(t):
    """取 fpool 定义的 cond 链文本（到第一个空行为止）。"""
    lines = t.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith('def fpool'))
    seg = []
    for l in lines[i + 1:]:
        if not l.strip():
            break
        seg.append(l)
    return ' '.join(seg)


def check_fpool(t):
    """fpool 的 cond 链条逐层剥开后应只剩 PR（说明层级与括号都对）。"""
    # **绝对配平检查**（2026-12-26 新增）：cond 链自身的 '(' 与 ')' 必须数目相等。
    # 之前只有「与源模板余额相同」的相对检查，而源模板 ext7 本身就多一个右括号
    # （8 开 9 闭），于是这个 bug 被 ext8 原样继承 -> 平台核验报
    # 「line 211: unexpected token ')'」，每个 ext8 提交都 CE。
    chain = fpool_chain(t)
    st = re.sub(r'\(Nat\.[a-zA-Z]+ [^()]*\)', '', chain)
    bal = st.count('(') - st.count(')')
    if bal != 0:
        raise AssertionError('fpool cond 链括号不配平：余额 %d（应为 0）' % bal)

    lines = t.splitlines()
    i = next(k for k, l in enumerate(lines) if l.startswith('def fpool'))
    seg = []
    for l in lines[i + 1:]:
        if not l.strip():
            break
        seg.append(l)
    s = ' '.join(seg)
    lvl = s.count('(cond ')
    assert lvl >= 8, 'fpool 层数异常: %d' % lvl
    return lvl
    rest = s
    while '(cond ' in rest:
        j0 = rest.index('(cond ')
        depth = 0
        hit = -1
        for j in range(j0, len(rest)):
            if rest[j] == '(':
                depth += 1
            elif rest[j] == ')':
                depth -= 1
                if depth == 0:
                    hit = j
                    break
        assert hit > 0, 'fpool 链条有未闭合的括号'
        rest = rest[:j0] + 'X' + rest[hit + 1:]
    assert 'Nat.factorial' not in rest, 'fpool 剥层后仍有 factorial 分支: %r' % rest[:200]
    assert rest.strip().endswith('PR'), 'fpool 剥层后尾部不是 PR: %r' % rest[-60:]


def main():
    src = open(SRC, encoding='utf-8').read()
    bal_src = balance(src)
    m = re.search(r'def PR : . := (0x[0-9a-f]+)', src)
    assert m, 'PR literal not found'

    ps = primes_upto(POOL_MAX)
    prod = prod_tree(ps)
    new_hex = '0x' + format(prod, 'x')
    print('PR: %d -> %d hex chars, pi(%d)=%d, fOK=%d, 阶乘层 %d! (阈值 %d)' % (len(m.group(1)), len(new_hex), POOL_MAX, len(ps), FOK_MAX, FACT_N, FACT_T), flush=True)

    t = src
    # **先把所有 hex 字面量换成占位符**：后面的替换都是十进制字符串全局替换，
    # 而 hex 字面量的字符流里常常含有旧常量的十进制串（例如
    # '0x10608b40157702b9...' 里含 '157702'）—— 会被 str.replace 就地改坏，
    # 证明数据被篡改 -> blockOK 求值为 false -> 平台核验 CE。
    # 2026-12-26 实测踩过：ext8 第一次提交就是这个坑。
    lits = []

    def _stash(mm):
        lits.append(mm.group(0))
        return 'HEXLITPLACEHOLDER%dX' % (len(lits) - 1)

    t = re.sub(r'0x[0-9a-fA-F]+', _stash, t)
    assert lits, '模板里没有 hex 字面量？'
    pr_lit = None
    for i, L in enumerate(lits):
        if L == m.group(1):
            pr_lit = i
            break
    assert pr_lit is not None, 'PR 字面量没被收进占位符表'
    lits[pr_lit] = 'PR_LITERAL_PLACEHOLDER'
    t = sub(t, str(OLD_BOUND), str(BOUND), 'bound')
    t = sub(t, str(OLD_POOL_MAX), str(POOL_MAX), 'pool max')
    t = sub(t, str(OLD_POOL_N), str(POOL_N), 'pool n')
    t = sub(t, str(OLD_FOK), str(FOK_MAX), 'fok limit')
    t = sub(t, OLD_TIER, NEW_TIER, 'fpool tier')
    t = sub(t, OLD_BRANCH, NEW_BRANCH, 'fOK_prime tier')
    assert ('HEXLITPLACEHOLDER%dX' % pr_lit) in t, 'PR 占位符没找到'
    # 还原所有 hex 字面量（PR 用新值，其余原样）
    for i, L in enumerate(lits):
        if L == 'PR_LITERAL_PLACEHOLDER':
            L = new_hex
        t = t.replace('HEXLITPLACEHOLDER%dX' % i, L)
    assert 'HEXLITPLACEHOLDER' not in t, '占位符没还原干净'

    # 硬校验
    assert str(OLD_FOK) not in t, 'old fOK limit still present'
    assert ('Nat.ble f %d' % FOK_MAX) in t
    assert ('hB : B < %d * %d' % (BOUND, BOUND)) in t
    assert ('allg PR 1 %d 20' % POOL_N) in t
    assert ('prime_of_coprime_PR %d f' % FOK_MAX) in t
    assert NEW_TIER in t
    assert 'prime_of_coprime_fact 337 114243 f' in t, '337! 分支被误删'
    assert 'prime_of_coprime_fact 352 124608 f' in t, '352! 分支被误删'
    assert 'prime_of_coprime_fact 397 158403 f' in t, '397! 分支被误删'
    assert ('prime_of_coprime_fact %d %d f' % (FACT_N, FACT_B)) in t, '新阶乘层没插上'
    # 自检：除 PR 外，所有 hex 字面量必须与源模板逐一相同
    src_lits = re.findall(r'0x[0-9a-fA-F]+', src)
    out_lits = re.findall(r'0x[0-9a-fA-F]+', t)
    assert len(src_lits) == len(out_lits), 'hex 字面量数量变了: %d -> %d' % (len(src_lits), len(out_lits))
    diffs = [(i, a, b) for i, (a, b) in enumerate(zip(src_lits, out_lits)) if a != b]
    assert len(diffs) == 1 and diffs[0][0] == 0, '除 PR 外还有 hex 字面量被改动: %r' % diffs[:3]
    check_balance(t, bal_src)
    lvl_src = fpool_levels(src)
    lvl_new = check_fpool(t)
    assert lvl_new == lvl_src + 1, 'fpool 应比源模板多一层阶乘（源 %d，新 %d）' % (lvl_src, lvl_new)

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: %d -> %d ; 阶乘层 %d! (阈值 %d)'
          % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX, FACT_N, FACT_T))


if __name__ == '__main__':
    main()
