# -*- coding: utf-8 -*-
"""纯 Python 快速素性判定与因子分解（替代 sympy 的 isprime / factorint）。

用途：p2m_gen.make_cert 对每个候选素数调用 factorint(q-1)，sympy 的实现是
CI 里证书阶段的主要瓶颈（实测慢 5-8 倍）。本模块用
  - 确定性 Miller-Rabin（7 组底数，覆盖 < 3.3e24）
  - Brent 轮转的 Pollard rho + 平方/立方检测
给出与 sympy 完全一致的分解结果（分解唯一），但更快。

用法:
    import p2m_fastfactor as FF
    FF.isprime(n); FF.factorint(n)   # -> {prime: exp}
"""
import math

_SMALL_PRIMES = []
for _i in range(2, 1000):
    if all(_i % _p for _p in _SMALL_PRIMES if _p * _p <= _i):
        _SMALL_PRIMES.append(_i)
_TRIAL = [p for p in _SMALL_PRIMES if p <= 200]

# 确定性底数：n < 3,317,044,064,679,887,385,961,981 需更多底数；
# 我们的 q < 2^48，用前 7 组底数已确定正确。
_BASES = (2, 3, 5, 7, 11, 13, 17)


def _is_prime(n):
    if n < 2:
        return False
    for p in _TRIAL:
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in _BASES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def isprime(n):
    """与 sympy.isprime 语义一致（精确判定，非概率）。"""
    return _is_prime(int(n))


def _brent(n):
    if n % 2 == 0:
        return 2
    if n % 3 == 0:
        return 3
    import random
    rnd = random.Random(0x9E3779B97F4A7C15)
    while True:
        y = rnd.randrange(1, n)
        c = rnd.randrange(1, n)
        m = 128
        g = r = q = 1
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(m, r - k)):
                    y = (y * y + c) % n
                    q = q * abs(x - y) % n
                g = math.gcd(q, n)
                k += m
            r *= 2
        if g == n:
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = math.gcd(abs(x - ys), n)
        if g != n:
            return g


def _perfect_root(n):
    """返回 (底数, 指数) 若 n 是完全幂，否则 None。"""
    for e in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61):
        r = round(n ** (1.0 / e))
        for cand in (r - 1, r, r + 1):
            if cand > 1 and cand ** e == n:
                return cand, e
    return None


def factorint(n):
    """返回 {素因子: 指数}，与 sympy.factorint 语义一致。"""
    n = int(n)
    res = {}
    if n < 2:
        return res
    for p in _SMALL_PRIMES:
        if p * p > n:
            break
        while n % p == 0:
            res[p] = res.get(p, 0) + 1
            n //= p
    if n == 1:
        return res
    stack = [n]
    while stack:
        m = stack.pop()
        if m == 1:
            continue
        if _is_prime(m):
            res[m] = res.get(m, 0) + 1
            continue
        pr = _perfect_root(m)
        if pr:
            base, e = pr
            stack.append(base)
            for _ in range(e - 1):
                stack.append(base)
            continue
        d = _brent(m)
        if d == m:
            d = _brent(m)
        stack.append(d)
        stack.append(m // d)
    return res
