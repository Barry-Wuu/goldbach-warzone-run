#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext7 模板生成 **ext8** 模板（素数池 POOL_MAX#、fOK = (POOL_MAX+1)^2 - 1）。

为什么要有 ext8（2026-12-26）：
  * ext7（池 157701#、fOK 24869920803）盖不住 part_11 grp05 的洞：
    洞 N = 60167809449778（块 60167809，hole 224889）。
    p <= 5569 时 N 只有 6 个表示（p=131,911,2027,2861,4337,4787），
    且这些 q 在 fOK 2.49e10 下都不可认证（fr 超限）。
  * 本地二分实测：F_LIMIT >= 1.9e11 该块才不���洞 -> POOL >= 436000#。
  * 换池必须同步加一级阶乘层（阈值 > POOL_MAX）：
    ext7 的 397! 层阈值 158404（= 398^2），新池需要再加一层 n!，
    其中 (n+1)^2 > POOL_MAX（如 POOL_MAX=436000 -> n=660，阈值 436921）。

**体积代价**：PR 字面量 = 所有 <= POOL_MAX 的素数之积（十六进制），
  436000# -> ~157 KB hex（ext7 的 57 KB 的 2.8 倍）。
  10 块半节点 inline 框架 ~520 KB，仍在平台 1 MB 上限内；20 块必须走平台 Definition。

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
NEW_TIER = ('cond (Nat.blt f 124609) (Nat.factorial 352) '
            '(cond (Nat.blt f 158404) (Nat.factorial 397) '
            '(cond (Nat.blt f %d) (Nat.factorial %d) PR)))' % (FACT_T, FACT_N))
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


def main():
    src = open(SRC, encoding='utf-8').read()
    m = re.search(r'def PR : . := (0x[0-9a-f]+)', src)
    assert m, 'PR literal not found'

    ps = primes_upto(POOL_MAX)
    prod = prod_tree(ps)
    new_hex = '0x' + format(prod, 'x')
    print('PR: %d -> %d hex chars, pi(%d)=%d, fOK=%d, 阶乘层 %d! (阈值 %d)'
          % (len(m.group(1)), len(new_hex), POOL_MAX, len(ps), FOK_MAX, FACT_N, FACT_T), flush=True)

    t = src
    # **先把 PR 字面量换成占位符**：后面的替换都是十进制字符串全局替换，
    # 而新 PR 的十六进制串里恰好含有旧常量时会被 str.replace 就地改坏。
    t = sub(t, m.group(1), 'PR_LITERAL_PLACEHOLDER', 'PR literal placeholder')
    t = sub(t, str(OLD_BOUND), str(BOUND), 'bound')
    t = sub(t, str(OLD_POOL_MAX), str(POOL_MAX), 'pool max')
    t = sub(t, str(OLD_POOL_N), str(POOL_N), 'pool n')
    t = sub(t, str(OLD_FOK), str(FOK_MAX), 'fok limit')
    t = sub(t, OLD_TIER, NEW_TIER, 'fpool tier')
    t = sub(t, OLD_BRANCH, NEW_BRANCH, 'fOK_prime tier')
    assert 'PR_LITERAL_PLACEHOLDER' in t
    t = t.replace('PR_LITERAL_PLACEHOLDER', new_hex)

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

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: %d -> %d ; 阶乘层 %d! (阈值 %d)'
          % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX, FACT_N, FACT_T))


if __name__ == '__main__':
    main()
