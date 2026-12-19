#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext5 模板生成 **规范** ext6 模板（素数池 124200#、fOK 15425888400）。

为什么要有 ext6 / 为什么只留一份框架：
  * 素数池越大，fOK 上限越高（fOK = (POOL_MAX+1)^2 - 1），能覆盖更大的 fr；
    grp05 的洞实测需要 fr 最大到 1.54e10，只有 124200# 的池才够。
  * 换池必须同步加一级阶乘层（阈值 > POOL_MAX），否则 gcd 盲区会让某些 f 失效：
    ext5 的 337! 层覆盖到 114244，新池 124200 需要再加一层 352!（阈值 124609）。

**平台侧只发布一份框架定义**（RSFrame_lib，由本模板生成），
所有战区的证明体都 import 它 —— 定义不占证明体的 1 MB 预算，
所以「最宽的一档」对所有人都是最优解，不必再按 grp 分别发布。

用法: python p2m_mk_tpl_ext6.py [src_tpl] [dst_tpl]
"""
import re, sys, os

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext5.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext6.lean')

POOL_MAX = 124200             # PR 覆盖的素数上界
POOL_N = POOL_MAX - 1
BOUND = POOL_MAX + 1
FOK_MAX = BOUND * BOUND - 1   # 15425888400
OLD_POOL_MAX = 114031         # ext5 的池
OLD_POOL_N = OLD_POOL_MAX - 1
OLD_BOUND = OLD_POOL_MAX + 1
OLD_FOK = 13003297023
OLD_TIER = 'cond (Nat.blt f 114244) (Nat.factorial 337) PR'
NEW_TIER = ('cond (Nat.blt f 114244) (Nat.factorial 337) '
            '(cond (Nat.blt f 124609) (Nat.factorial 352) PR)')
NL = chr(10)
# fOK_prime 末尾的 PR 分支要变成「352! 分支 + PR 分支」（不是替换掉 337! 分支）
OLD_BRANCH = ("    rw [blt_f c7, cond_false] at h3'" + NL +
              "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)
NEW_BRANCH = ("    rw [blt_f c7, cond_false] at h3'" + NL +
              "    by_cases c8 : f < 124609" + NL +
              "    · rw [blt_t c8, cond_true] at h3'" + NL +
              "      exact prime_of_coprime_fact 352 124608 f (by norm_num) h1' (by omega) h3'" + NL +
              "    rw [blt_f c8, cond_false] at h3'" + NL +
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
    # 而新 PR 的十六进制串里恰好含有旧常量（'80999'/'114030' 等），
    # 直接替换会把 PR 写坏（2026-12-19 ext6 实测：PR 只被 2、3 整除，
    # 平台编译报 allg PR 1 124199 20 = true 为 false，根因就在这里）。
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
    assert 'prime_of_coprime_fact 352 124608 f' in t, '352! 分支没插上'
    assert 'prime_of_coprime_fact 284 81224 f' not in t

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: %d -> %d' % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX))


if __name__ == '__main__':
    main()
