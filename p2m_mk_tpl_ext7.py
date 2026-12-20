#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext6 模板生成 **规范** ext7 模板（素数池 157701#、fOK 24869920803）。

为什么要有 ext7 / 为什么需要更宽的池：
  * ext6 的 fOK 上限 15425888400（池 124200#）覆盖不了 grp17-p4 s15b 的洞
    n=53669108855746（块 53669100-53669119）：最小 fr = 24869837281
    （p=3347, q=53669108852399），需要 POOL >= 157701。
  * 157702^2 - 1 = 24869920803 >= 24869837281，恰好覆盖。
  * 换池必须同步加一级阶乘层（阈值 > POOL_MAX）：
    ext6 的 352! 层阈值 124609（= 353^2），新池 157701 需要再加一层
    397!（阈值 158404 = 398^2 > 157701）。

**平台侧仍然只有一份共享框架定义**：ext7 的框架比 ext6 更宽（层级是超集），
但 ext7 的 PR 字面量更大（~57 KB hex），20 块 inline 会超 1 MB，
所以 ext7 只用于 10 块半节点（inline 框架 ~500 KB，稳在 1 MB 内）。
20 块默认仍走 ext6 + RSFrame_lib。

用法: python p2m_mk_tpl_ext7.py [src_tpl] [dst_tpl]
"""
import re, sys, os

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext6.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext7.lean')

POOL_MAX = 157701             # PR 覆盖的素数上界
POOL_N = POOL_MAX - 1         # 157700
BOUND = POOL_MAX + 1          # 157702
FOK_MAX = BOUND * BOUND - 1   # 24869920803
OLD_POOL_MAX = 124200         # ext6 的池
OLD_POOL_N = OLD_POOL_MAX - 1
OLD_BOUND = OLD_POOL_MAX + 1
OLD_FOK = 15425888400
OLD_TIER = ('cond (Nat.blt f 114244) (Nat.factorial 337) '
            '(cond (Nat.blt f 124609) (Nat.factorial 352) PR)')
NEW_TIER = ('cond (Nat.blt f 114244) (Nat.factorial 337) '
            '(cond (Nat.blt f 124609) (Nat.factorial 352) '
            '(cond (Nat.blt f 158404) (Nat.factorial 397) PR)))')
NL = chr(10)
# fOK_prime 末尾的 PR 分支要变成「397! 分支 + PR 分支」
OLD_BRANCH = ("    rw [blt_f c8, cond_false] at h3'" + NL +
              "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)
NEW_BRANCH = ("    rw [blt_f c8, cond_false] at h3'" + NL +
              "    by_cases c9 : f < 158404" + NL +
              "    · rw [blt_t c9, cond_true] at h3'" + NL +
              "      exact prime_of_coprime_fact 397 158403 f (by norm_num) h1' (by omega) h3'" + NL +
              "    rw [blt_f c9, cond_false] at h3'" + NL +
              "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)


def primes_upto(n):
    s = bytearray([1]) * (n + 1)
    s[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(range(i * i, n + 1, i)))
    return [i for i in range(n + 1) if s[i]]


def sub(t, old, new, why):
    assert old in t, 'not found (%s): %r' % (why, old[:70])
    return t.replace(old, new)


def main():
    src = open(SRC, encoding='utf-8').read()
    m = re.search(r'def PR : . := (0x[0-9a-f]+)', src)
    assert m, 'PR literal not found'

    ps = primes_upto(POOL_MAX)
    prod = 1
    for x in ps:
        prod *= x
    new_hex = '0x' + format(prod, 'x')
    print('PR: %d -> %d hex chars, pi(%d)=%d'
          % (len(m.group(1)), len(new_hex), POOL_MAX, len(ps)))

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
    assert 'prime_of_coprime_fact 397 158403 f' in t, '397! 分支没插上'

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: %d -> %d' % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX))


if __name__ == '__main__':
    main()