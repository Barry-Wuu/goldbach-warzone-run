#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext3 模板生成 ext4 模板：素数池扩到 77383#，fOK 上限提到 5988285455。

背景
----
ext3 的池是 42112#、fOK 上限 1773504768 = 42113^2 - 1。证书的「余因子」
fr = F / prodP(ps) 必须 <= fOK 上限，且 fr 必须是**池外**的素数
（fOK 要求 gcd(fr, fpool fr) = 1）。

于是 fOK 上限被两件事同时卡住：
  1) 上限 = (POOL_MAX+1)^2 - 1（prime_of_coprime_PR 只在这一段内成立）；
  2) POOL_MAX 必须 < fpool 最高阶乘层的阈值，否则池里的素数 fr 会「落进池里」
     -> gcd != 1 -> fOK 判 false（ext3 用 205! / 42436 解决了 42112 的盲区）。

实测（grp04 的洞）：
  k0473b n=52129453804156 -> 需要 fr >= 1995614953 -> POOL >= 44672
  k1104b n=52142076981208 -> 需要 fr >= 2341359541 -> POOL >= 48387
  k0683b n=52133641150358 -> 需要 fr >= 5988242723 -> POOL >= 77383

ext4 取 POOL_MAX = 77383（覆盖上面三例）：
  BOUND   = 77384
  FOK_MAX = 77384^2 - 1 = 5988285455  >= 5988242723  ✓
阶乘层再加一级 278!（阈值 77841 = 279^2 > 77383）：
  池里的素数（<= 77383）全部落在 278! 层里，gcd 判定不盲区；
  77841 以上的 fr 必然 > 77383，不在池里。✓

体积：PR 字面量从 15111 hex chars 涨到约 27900（+12.8 KB）。
20 块一个文件已经贴着 1 MB 上限，所以 ext4 只用于**拆成 10 块**的节点
（半块文件约 760 KB，余量充足）。20 块的节点请继续用 ext2/ext3。

用法: python p2m_mk_tpl_ext4.py [src_tpl] [dst_tpl]
"""
import re, sys, os

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext3.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext4.lean')

POOL_MAX = 77383              # PR 覆盖的素数上界
POOL_N = POOL_MAX - 1         # allg PR 1 POOL_N 覆盖 [2, POOL_MAX]
BOUND = POOL_MAX + 1          # 证明里用的 (POOL_MAX+1)^2
FOK_MAX = BOUND * BOUND - 1   # fOK 上限 = (POOL_MAX+1)^2 - 1
OLD_FOK = 1773504768          # ext3 的上限
OLD_POOL_MAX = 42112
LE = chr(0x2264)              # <=


def primes_upto(n):
    s = bytearray([1]) * (n + 1)
    s[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(range(i * i, n + 1, i)))
    return [i for i in range(n + 1) if s[i]]


def sub(t, old, new, why, count=1):
    assert old in t, 'not found (%s): %r' % (why, old[:70])
    if count == 0:
        return t.replace(old, new)
    return t.replace(old, new, count)


def main():
    src = open(SRC, encoding='utf-8').read()
    m = re.search(r'def PR : . := (0x[0-9a-f]+)', src)
    assert m, 'PR literal not found'

    ps = primes_upto(POOL_MAX)
    prod = 1
    for x in ps:
        prod *= x
    new_hex = '0x' + format(prod, 'x')
    print('PR: %d -> %d hex chars (+%d bytes), pi(%d)=%d'
          % (len(m.group(1)), len(new_hex), len(new_hex) - len(m.group(1)), POOL_MAX, len(ps)))

    t = src

    # 1) 素数池字面量
    t = sub(t, m.group(1), new_hex, 'PR literal')

    # 2) PR_ok 覆盖范围
    t = sub(t, 'theorem PR_ok : allg PR 1 %d 20 = true' % (OLD_POOL_MAX - 1),
            'theorem PR_ok : allg PR 1 %d 20 = true' % POOL_N, 'PR_ok')

    # 3) prime_of_coprime_PR 的界与 minFac 上界
    t = sub(t, 'hB : B < %d * %d' % (OLD_POOL_MAX + 1, OLD_POOL_MAX + 1),
            'hB : B < %d * %d' % (BOUND, BOUND), 'hB')
    t = sub(t, 'have hk : q.minFac %s %d := by' % (LE, OLD_POOL_MAX),
            'have hk : q.minFac %s %d := by' % (LE, POOL_MAX), 'hk')
    t = sub(t, 'have h1 : %d %s q.minFac := by omega' % (OLD_POOL_MAX + 1, LE),
            'have h1 : %d %s q.minFac := by omega' % (BOUND, LE), 'h1')
    t = sub(t, 'allg_sound 20 PR 1 %d PR_ok' % (OLD_POOL_MAX - 1),
            'allg_sound 20 PR 1 %d PR_ok' % POOL_N, 'allg_sound')

    # 4) fpool 加一级 278!（阈值 77841 = 279^2 > POOL_MAX 77383）
    t = sub(t, 'cond (Nat.blt f 42436) (Nat.factorial 205) PR',
            'cond (Nat.blt f 42436) (Nat.factorial 205) '
            '(cond (Nat.blt f 77841) (Nat.factorial 278) PR)', 'fpool tier')

    # 5) fOK_prime：多一个 278! 分支
    old5 = ("    by_cases c5 : f < 42436\n"
            "    · rw [blt_t c5, cond_true] at h3'\n"
            "      exact prime_of_coprime_fact 205 42435 f (by norm_num) h1' (by omega) h3'\n"
            "    rw [blt_f c5, cond_false] at h3'\n"
            "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % OLD_FOK)
    new5 = ("    by_cases c5 : f < 42436\n"
            "    · rw [blt_t c5, cond_true] at h3'\n"
            "      exact prime_of_coprime_fact 205 42435 f (by norm_num) h1' (by omega) h3'\n"
            "    rw [blt_f c5, cond_false] at h3'\n"
            "    by_cases c6 : f < 77841\n"
            "    · rw [blt_t c6, cond_true] at h3'\n"
            "      exact prime_of_coprime_fact 278 77840 f (by norm_num) h1' (by omega) h3'\n"
            "    rw [blt_f c6, cond_false] at h3'\n"
            "    exact prime_of_coprime_PR %d f (by norm_num) h1' h2' h3'" % FOK_MAX)
    t = sub(t, old5, new5, 'fOK_prime tier')

    # 6) fOK 上限
    t = sub(t, 'Nat.ble f %d' % OLD_FOK, 'Nat.ble f %d' % FOK_MAX, 'fOK limit')
    # 其余 prime_of_coprime_PR <OLD_FOK> 的出现（fOK_prime 分支）已在第 5 步替换
    assert 'prime_of_coprime_PR %d f' % OLD_FOK not in t

    # 7) 文档注释
    t = sub(t, 'the product of the primes up to `%d`' % OLD_POOL_MAX,
            'the product of the primes up to `%d`' % POOL_MAX, 'doc1')
    IN = chr(0x2208)
    t = sub(t, 'every `i %s [2, %d]` shares a factor with it' % (IN, OLD_POOL_MAX),
            'every `i %s [2, %d]` shares a factor with it' % (IN, POOL_MAX), 'doc1b')
    t = sub(t, 'every `i %s [2, %d]` shares a factor with `PR`' % (IN, OLD_POOL_MAX),
            'every `i %s [2, %d]` shares a factor with `PR`' % (IN, POOL_MAX), 'doc2')
    t = sub(t, 'is prime when `B < %d ^ 2`' % (OLD_POOL_MAX + 1),
            'is prime when `B < %d ^ 2`' % BOUND, 'doc3')
    t = sub(t, '`f` is prime: `f = 2`, or `2 %s f < %d ^ 2`' % (LE, OLD_POOL_MAX + 1),
            '`f` is prime: `f = 2`, or `2 %s f < %d ^ 2`' % (LE, BOUND), 'doc4')

    # 硬校验
    assert str(OLD_FOK) not in t, 'old fOK limit still present'
    assert ('Nat.ble f %d' % FOK_MAX) in t
    assert ('hB : B < %d * %d' % (BOUND, BOUND)) in t
    assert ('allg PR 1 %d 20' % POOL_N) in t
    assert ('prime_of_coprime_PR %d f' % FOK_MAX) in t
    assert 'cond (Nat.blt f 77841) (Nat.factorial 278) PR' in t
    assert 'prime_of_coprime_fact 278 77840 f' in t
    assert 'prime_of_coprime_fact 205 42435 f' in t
    assert '191 36863' not in t
    assert "205 42435 f (by norm_num) h1' (by omega) h3'" in t

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: %d -> %d' % (OLD_FOK, FOK_MAX, OLD_POOL_MAX, POOL_MAX))


if __name__ == '__main__':
    main()
