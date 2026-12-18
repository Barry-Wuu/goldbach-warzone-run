#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 ext2 模板生成 ext3 模板：扩大素数池 PR 与 fOK 上限。

背景
----
ext2 框架的 fOK 上限是 1350048048 = 36743^2 - 1，素数池 PR 覆盖 <= 36742。
证书的「余因子」 fr = F / prodP(ps) 必须 <= 1350048048。
但 q-1 里的大素因子（常见 1.7e9 ~ 6.6e12）装不进 ps（f 只有 15 bit），
只能当 fr，于是该 q 根本拿不到证书 -> 块覆盖留下「洞」。

实例：block 52677379 的 n = 52677379348672，12 个候选 q（p <= 5569 的素数）
全部因 q-1 含 > 1.35e9 的素因子而无法出证书，ext2 直接报
    RuntimeError: no restorable q for hole 174336 (block 52677379)

ext3 把素数池扩到 <= 42112（PR 字面量只涨 1939 字节），
fOK 上限提到 42113^2 - 1 = 1773504768，于是 fr = 1773410293 的那个
候选 q 可以出证书，洞消失（holes: 0）。

fr 不参与打包（由 F / prodP(ps) 现算），所以 ps 的 15 bit 布局完全不用动。

用法: python p2m_mk_tpl_ext3.py [src_tpl] [dst_tpl]
"""
import re, sys, os

WD = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(WD, 'p2m_tpl_ext2.lean')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WD, 'p2m_tpl_ext3.lean')

POOL_MAX = 42112              # PR 覆盖的素数上界
POOL_N = POOL_MAX - 1         # allg PR 1 POOL_N  覆盖 [2, POOL_MAX]
BOUND = POOL_MAX + 1          # 证明里用的 (POOL_MAX+1)^2
FOK_MAX = BOUND * BOUND - 1   # fOK 上限 = (POOL_MAX+1)^2 - 1
OLD_FOK = 1350048048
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
    m2 = re.search(r'theorem PR_ok : allg PR 1 (\d+) 20 = true', t)
    assert m2, 'PR_ok not found'
    t = sub(t, m2.group(0),
            'theorem PR_ok : allg PR 1 %d 20 = true' % POOL_N, 'PR_ok')

    # 3) prime_of_coprime_PR 的界与证明里的三个数字
    m3 = re.search(r'hB : B < (\d+) \* (\d+)', t)
    assert m3, 'prime_of_coprime_PR bound not found'
    old_b = m3.group(2)
    t = sub(t, 'hB : B < %s * %s' % (old_b, old_b),
            'hB : B < %d * %d' % (BOUND, BOUND), 'hB')
    t = sub(t, 'have hk : q.minFac %s %s := by' % (LE, int(old_b) - 1),
            'have hk : q.minFac %s %d := by' % (LE, POOL_MAX), 'hk')
    t = sub(t, 'have h1 : %s %s q.minFac := by omega' % (old_b, LE),
            'have h1 : %d %s q.minFac := by omega' % (BOUND, LE), 'h1')
    t = sub(t, 'allg_sound 20 PR 1 %d PR_ok' % (int(old_b) - 2),
            'allg_sound 20 PR 1 %d PR_ok' % POOL_N, 'allg_sound')

    # 4b) 消除 fOK 的「素数池盲区」
    #     fpool 的最高层用素数池 PR。池扩到 42112 后，落在 [36864, 42112] 的
    #     素数 fr 会「落进池里」-> gcd(fr, PR) != 1 -> fOK 判 false ->
    #     certOK 失败 -> seg 为 false（平台侧表现为 CE）。
    #     修法：把阶乘层从 191! 提到 205!（上界 42436），让 PR 层只负责
    #     f >= 42436 的情形；这些 f 必然 > 42112，不在池里 -> 盲区消失。
    t = sub(t, 'cond (Nat.blt f 36864) (Nat.factorial 191) PR',
            'cond (Nat.blt f 42436) (Nat.factorial 205) PR', 'fpool tier')
    t = sub(t, 'by_cases c5 : f < 36864',
            'by_cases c5 : f < 42436', 'fOK_prime tier test')
    t = sub(t, "exact prime_of_coprime_fact 191 36863 f (by norm_num) h1' (by omega) h3'",
            "exact prime_of_coprime_fact 205 42435 f (by norm_num) h1' (by omega) h3'",
            'fOK_prime 205!')

    # 4) fOK 上限
    t = sub(t, 'Nat.ble f %d' % OLD_FOK, 'Nat.ble f %d' % FOK_MAX, 'fOK limit')
    t = sub(t, 'prime_of_coprime_PR %d f' % OLD_FOK,
            'prime_of_coprime_PR %d f' % FOK_MAX, 'prime_of_coprime_PR arg')

    # 5) 文档注释
    t = sub(t, 'the product of the primes up to ' + chr(96) + '31622' + chr(96),
            'the product of the primes up to ' + chr(96) + str(POOL_MAX) + chr(96), 'doc1', 0)
    t = sub(t, 'every ' + chr(96) + 'i ' + chr(0x2208) + ' [2, 31622]' + chr(96),
            'every ' + chr(96) + 'i ' + chr(0x2208) + ' [2, %d]' % POOL_MAX + chr(96), 'doc2', 0)
    t = sub(t, 'is prime when ' + chr(96) + 'B < 31623 ^ 2' + chr(96),
            'is prime when ' + chr(96) + 'B < %d ^ 2' % BOUND + chr(96), 'doc3', 0)
    t = sub(t, 'or ' + chr(96) + '2 %s f < 31623 ^ 2' % LE,
            'or ' + chr(96) + '2 %s f < %d ^ 2' % (LE, BOUND), 'doc4', 0)

    # 硬校验
    assert str(OLD_FOK) not in t, 'old fOK limit still present'
    assert '36743' not in t, 'old bound still present'
    assert '36741' not in t, 'old allg range still present'
    assert '31622' not in t, 'old pool comment still present'
    assert '31623' not in t, 'old pool comment still present'
    assert ('Nat.ble f %d' % FOK_MAX) in t
    assert ('hB : B < %d * %d' % (BOUND, BOUND)) in t
    assert ('allg PR 1 %d 20' % POOL_N) in t
    assert ('prime_of_coprime_PR %d f' % FOK_MAX) in t
    assert 'cond (Nat.blt f 42436) (Nat.factorial 205) PR' in t
    assert 'prime_of_coprime_fact 205 42435 f' in t
    assert '191 36863' not in t

    open(DST, 'w', encoding='utf-8').write(t)
    print('wrote %s (%d bytes)' % (DST, os.path.getsize(DST)))
    print('fOK limit: %d -> %d ; pool: 36742 -> %d' % (OLD_FOK, FOK_MAX, POOL_MAX))


if __name__ == '__main__':
    main()
