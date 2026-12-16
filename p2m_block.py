# -*- coding: utf-8 -*-
"""Richstein 块证书构造（正确算法）。

Q 构造：每个偶数 n 取其「最优有证书伙伴」 q(n) = n - p(n)，
  p(n) = max{ p <= 5569 素数 : n - p 是块内素数且有 Pocklington 证书 }。
  Q = sorted(set of q(n))。
walk：按 Q 升序，d = 相邻间隔，mask 不通过时把失败偶数的次优伙伴补进 Q 后重跑。
"""
import sys, json, time, importlib
import numpy as np
sys.path.insert(0, r'.')
import p2m_gen; importlib.reload(p2m_gen)
from p2m_gen import (make_cert, seg_primes, base_primes, SPM3, EV,
                     PSMALL_MAX, RMAX, FMAX)
import p2m_seg_sim; importlib.reload(p2m_seg_sim)

EVEN_MASK = sum(1 << i for i in range(0, 5567, 2))


def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo


def build_partners(qs, psmalls, start, end, topk=6):
    """为每个偶数 n 算 top-k 个伙伴 p（p 从大到小）。返回 (span, topk) int32 数组。"""
    span = end - start
    tops = [np.full(span, -1, dtype=np.int32) for _ in range(topk)]
    fill = np.zeros(span, dtype=np.int8)
    for p in reversed(psmalls):          # p 从大到小
        lo, hi = start - p, end - p
        i0 = np.searchsorted(qs, lo)
        i1 = np.searchsorted(qs, hi)
        sel = qs[i0:i1]
        nn = sel + p
        ok = (nn >= start) & (nn < end)
        row = np.full(span, -1, dtype=np.int32)
        row[nn[ok] - start] = p
        todo = (row >= 0) & (fill < topk)
        idx = np.where(todo)[0]
        if idx.size == 0:
            continue
        cnt = fill[idx]
        for r in range(topk):
            sub = idx[cnt == r]
            if sub.size:
                tops[r][sub] = row[sub]
        fill[idx] = cnt + 1
    return np.stack(tops, axis=1)


def dmax_of(M, lo):
    miss = ~M & EVEN_MASK
    x = miss >> lo
    if x == 0:
        return 5567
    return min(5567, lo + (x & -x).bit_length() - 1)


def walk(Q, certs, start, end):
    """返回 (recs, failinfo)。failinfo=None 表示全程通过。"""
    pos = start - 8192
    M = 0
    recs = []
    last_q = None
    for q in Q:
        if q < pos:
            continue
        d = q - pos + 3
        if d < 3 or d > 32768:
            continue
        lo = start - pos if start >= pos else 0
        if d > 5567 and lo < 5567:
            continue
        em = emask(d, lo)
        if (M & em) != em:
            # 找出第一个未覆盖的偶数位置
            bad = em & ~M
            i = (bad & -bad).bit_length() - 1
            return recs, dict(pos=pos, d=d, q=q, lo=lo, n=pos + i), M, pos
        recs.append((d, q))
        M = (M >> d) | SPM3
        pos = q + 3
        last_q = q
    return recs, None, M, pos


def main():
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 150000000
    start = B * 1000000
    end = min(4 * 10 ** 14, (B + 1) * 1000000)
    t0 = time.time()
    print('block b=%d [%d,%d)' % (B, start, end))

    psmalls = [p for p in seg_primes(3, PSMALL_MAX, base_primes(100)) ]
    primes = seg_primes(start - 8192, end - 1, base_primes(int(end ** 0.5) + 2))
    print('  primes %d  small %d  (%.1fs)' % (len(primes), len(psmalls), time.time() - t0))

    certs = {}
    for q in primes:
        c = make_cert(q)
        if c:
            certs[q] = c
    qa = np.array(sorted(certs.keys()), dtype=np.int64)
    print('  with cert %d (%.1f%%)  (%.1fs)' % (len(qa), 100.0 * len(qa) / len(primes), time.time() - t0))

    print('  building partners ...')
    P = build_partners(qa, psmalls, start, end, topk=6)
    print('  partners done (%.1fs)' % (time.time() - t0))

    # 初始 Q：每个偶数取最优伙伴
    best = P[:, 0]
    have = best >= 0
    q_of_n = np.where(have, np.arange(start, end) - best, -1)
    Q = set(int(x) for x in q_of_n[have])
    print('  Q initial %d  (%.1fs)' % (len(Q), time.time() - t0))

    # 迭代修正
    for rnd in range(400):
        Qs = sorted(Q)
        recs, fail, _M, _P = walk(Qs, certs, start, end)
        if fail is None:
            print('  ROUND %d PASS  steps=%d  (%.1fs)' % (rnd, len(recs), time.time() - t0))
            break
        n = fail['n']
        if n < start or n >= end:
            print('  fail n out of range', n); break
        row = P[n - start]
        added = None
        for p in row[1:]:
            if p < 0:
                continue
            q2 = n - int(p)
            if q2 in certs and q2 not in Q:
                added = q2
                break
        if added is None:
            print('  no alternative partner for n=%d ; row=%s' % (n, row[:4]))
            break
        Q.add(added)
    else:
        print('  did not converge')

    Qs = sorted(Q)
    recs, fail, finalM, finalpos = walk(Qs, certs, start, end)
    print('  final: |Q|=%d steps=%d fail=%s' % (len(Qs), len(recs), fail))
    if recs:
        ds = [d for d, q in recs]
        print('  d: min %d max %d avg %.1f sum %d' % (min(ds), max(ds), sum(ds) / len(ds), sum(ds)))
        print('  final pos=%d end=%d gap=%d' % (recs[-1][1] + 3, end, end - recs[-1][1] - 3))
    json.dump({'B': B, 'start': start, 'end': end,
               'recs': [[d, q] for d, q in recs],
               'finalM': hex(finalM), 'finalpos': finalpos,
               'certs': {str(k): v for k, v in certs.items()}},
              open('p2m_block_%d_walk.json' % B, 'w'))
    print('  saved (%.1fs)' % (time.time() - t0))


if __name__ == '__main__':
    main()
