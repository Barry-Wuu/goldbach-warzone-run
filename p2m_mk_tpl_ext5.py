#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext4 模板生成 ext5 模板：素数池扩到 114031#，fOK 上限提到 13003297023。

背景
----
grp05 的两个硬洞（20 块 -> 10 块 + ext4 仍然失败）：
  k0014b_h1  hole 213778 (block 52160261) -> 需要 fr >= 11979848767
  k0592b_h1  hole  59021 (block 52171821) -> 需要 fr >= 11376323837
ext4 的 fOK 上限是 5988283455（77384^2-1），差一倍，救不回来。

ext5 取 POOL_MAX = 114031（素数）：
  BOUND   = 114032
  FOK_MAX = 114032^2 - 1 = 13003297023（比实测最大 fr 富余 8.5%）
阶乘层加一级 337!（阈值 114244 = 338^2 > 114031）：
  池里的素数（<= 114031）全部落在 337! 层里，gcd 判定无盲区；
  114244 以上的 fr 必然 > 114031，不在池里。✓

体积：PR 字面量从约 27900 hex chars 涨到约 37100（+11 KB）。
10 块节点约 565 KB，仍在 1 MB 内；20 块仍然放不下（继续用 ext2/ext3）。

用法: python p2m_mk_tpl_ext5.py [src_tpl] [dst_tpl]
"""
import os
import re
import sys

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext4.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext5.lean')

POOL_MAX = 114031
POOL_N = POOL_MAX - 1          # allg PR 1 POOL_N 覆盖 [2, POOL_MAX]
BOUND = POOL_MAX + 1
FOK_MAX = BOUND * BOUND - 1
OLD_FOK = 5988283455           # ext4 的上限
OLD_POOL_MAX = 77383
TIER_FACT = 337                # 新阶乘层 n!
TIER_HI = (TIER_FACT + 1) ** 2  # 114244，阈值 = (n+1)^2
OLD_TIER_HI = 77841            # ext4: 278! 的阈值
OLD_TIER_FACT = 278


def primes_upto(n):
    s = bytearray([1]) * (n + 1)
    s[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(range(i * i, n + 1, i)))
    return [i for i in range(n + 1) if s[i]]


def sub(t, old, new, why):
    assert old in t, 'not found (%s): %r' % (why, old[:80])
    return t.replace(old, new, 1)


def main():
    assert TIER_HI > POOL_MAX, (TIER_HI, POOL_MAX)
    assert FOK_MAX >= 11979848767, FOK_MAX

    src = open(SRC, encoding='utf-8').read()
    m = re.search(r'def PR : . := (0x[0-9a-f]+)', src)
    assert m, 'PR literal not found'

    prod = 1
    for x in primes_upto(POOL_MAX):
        prod *= x
    new_hex = '0x' + format(prod, 'x')
    print('PR: %d -> %d hex chars (+%d bytes), pi(%d)=%d'
          % (len(m.group(1)), len(new_hex), len(new_hex) - len(m.group(1)),
             POOL_MAX, len(primes_upto(POOL_MAX))))

    t = src
    t = sub(t, m.group(1), new_hex, 'PR literal')
    t = sub(t, 'theorem PR_ok : allg PR 1 %d 20 = true' % (OLD_POOL_MAX - 1),
            'theorem PR_ok : allg PR 1 %d 20 = true' % POOL_N, 'PR_ok')
    t = sub(t, 'hB : B < %d * %d' % (OLD_POOL_MAX + 1, OLD_POOL_MAX + 1),
            'hB : B < %d * %d' % (BOUND, BOUND), 'hB')
    t = sub(t, 'have hk : q.minFac ≤ %d := by' % OLD_POOL_MAX,
            'have hk : q.minFac ≤ %d := by' % POOL_MAX, 'hk')
    t = sub(t, 'have h1 : %d ≤ q.minFac := by omega' % (OLD_POOL_MAX + 1),
            'have h1 : %d ≤ q.minFac := by omega' % BOUND, 'h1')
    t = sub(t, 'allg_sound 20 PR 1 %d PR_ok' % (OLD_POOL_MAX - 1),
            'allg_sound 20 PR 1 %d PR_ok' % POOL_N, 'allg_sound')

    # fpool：在 278! 那一档后面再插一级 337!
    old_tier = ('cond (Nat.blt f %d) (Nat.factorial %d) PR'
                % (OLD_TIER_HI, OLD_TIER_FACT))
    new_tier = ('cond (Nat.blt f %d) (Nat.factorial %d) '
                '(cond (Nat.blt f %d) (Nat.factorial %d) PR)'
                % (OLD_TIER_HI, OLD_TIER_FACT, TIER_HI, TIER_FACT))
    t = sub(t, old_tier, new_tier, 'fpool tier')

    # fOK_prime：补 337! 分支
    old5 = ("    rw [blt_f c6, cond_false] at h3'\n"
            "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % OLD_FOK)
    new5 = ("    rw [blt_f c6, cond_false] at h3'\n"
            "    by_cases c7 : f < %d\n"
            "    · rw [blt_t c7, cond_true] at h3'\n"
            "      exact prime_of_coprime_fact %d %d f (by norm_num) h1' (by omega) h3'\n"
            "    rw [blt_f c7, cond_false] at h3'\n"
            "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'"
            % (TIER_HI, TIER_FACT, TIER_HI - 1, FOK_MAX))
    t = sub(t, old5, new5, 'fOK_prime tier')

    t = sub(t, 'Nat.ble f %d' % OLD_FOK, 'Nat.ble f %d' % FOK_MAX, 'fOK limit')
    assert 'prime_of_coprime_PR %d f' % OLD_FOK not in t
    assert str(OLD_FOK) not in t

    # 文档注释（有则改，无则跳过）
    for old, new in [
        ('primes up to `%d`' % OLD_POOL_MAX, 'primes up to `%d`' % POOL_MAX),
        ('`i ∈ [2, %d]`' % OLD_POOL_MAX, '`i ∈ [2, %d]`' % POOL_MAX),
        ('`B < %d ^ 2`' % (OLD_POOL_MAX + 1), '`B < %d ^ 2`' % BOUND),
        ('`f < %d ^ 2`' % (OLD_POOL_MAX + 1), '`f < %d ^ 2`' % BOUND),
        ('< %d ^ 2`' % (OLD_POOL_MAX + 1), '< %d ^ 2`' % BOUND),
    ]:
        t = t.replace(old, new)

    # 硬校验
    assert ('Nat.ble f %d' % FOK_MAX) in t
    assert ('hB : B < %d * %d' % (BOUND, BOUND)) in t
    assert ('allg PR 1 %d 20' % POOL_N) in t
    assert ('prime_of_coprime_PR %d f' % FOK_MAX) in t
    assert ('cond (Nat.blt f %d) (Nat.factorial %d) PR' % (TIER_HI, TIER_FACT)) in t
    assert ('prime_of_coprime_fact %d %d f' % (TIER_FACT, TIER_HI - 1)) in t
    assert ('prime_of_coprime_fact %d %d f' % (OLD_TIER_FACT, OLD_TIER_HI - 1)) in t

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK: %d -> %d ; pool: %d -> %d' % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX))


if __name__ == '__main__':
    main()
