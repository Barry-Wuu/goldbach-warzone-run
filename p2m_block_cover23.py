# -*- coding: utf-8 -*-
"""Richstein 块证书构造（最小覆盖集 + 反向删除精简）。

原理：
  模板 stepOK 要求：走到 q_i 时，[start, q_i+3) 内偶数已被 q_1..q_{i-1} 覆盖。
  又单条记录 q 只覆盖 n = q + p (p<=5569 奇素数)，故 q 覆盖不到 n < q+3。
  ⇒ 若 Q 是全体偶数的覆盖集，排序后前缀条件自动满足（反证：q_i > F_i-3
    则 F_i 必由 q_j (j>=i) 覆盖，得 F_i = q_j+p >= q_i+3，矛盾）。
  ⇒ 问题化为纯最小覆盖集（与顺序无关）。

做法：
  1. Q0 = 全部带 Pocklington 证书的奇素数（覆盖必成立）
  2. 反向删除：逐个尝试移除 q，若其覆盖的每个 n 仍有 ≥2 个覆盖者则删
  3. 用精简后的 Q 走 walk 验证

用法: python p2m_block_cover.py <B> [--order asc|desc|gain]
输出: p2m_block_<B>_walk_cover.json
"""
import sys, os, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2m_gen import make_cert, seg_primes, base_primes, PSMALL_MAX, SPM3, EV


def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo


def walk(Q, start, end):
    pos = start - 8192
    M = 0
    recs = []
    for q in Q:
        d = q - pos + 3
        if d < 2 or d > 32768:
            return recs, dict(pos=pos, q=q, d=d, why='d range'), M, pos
        lo = start - pos if start >= pos else 0
        em = emask(d, lo)
        if (M & em) != em:
            bad = em & ~M
            i = (bad & -bad).bit_length() - 1
            return recs, dict(pos=pos, d=d, q=q, lo=lo, n=pos + i, why='mask'), M, pos
        recs.append((d, q))
        M = (M >> d) | SPM3
        pos = q + 3
    return recs, None, M, pos


def main():
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 52900000
    order = 'gain'
    for a in sys.argv[2:]:
        if a.startswith('--order='):
            order = a.split('=', 1)[1]
    start = B * 1000000
    end = min(4 * 10 ** 14, (B + 1) * 1000000)
    span = end - start
    NK = span // 2
    t0 = time.time()
    print('block b=%d [%d,%d) span=%d  order=%s' % (B, start, end, span, order), flush=True)

    primes = seg_primes(start - 10000, end - 1, base_primes(int(end ** 0.5) + 2))
    certs = {}
    for q in primes:
        c = make_cert(q)
        if c and c['R'] < (1 << 23):
            certs[q] = c
    qa = sorted(certs)
    print('  primes %d | cert %d | (%.1fs)' % (len(primes), len(qa), time.time() - t0), flush=True)

    P = np.array([p for p in seg_primes(3, PSMALL_MAX, base_primes(100))
                  if p % 2 == 1 and p >= 3], dtype=np.int64)
    print('  odd small primes %d' % len(P), flush=True)

    # 每个 q 覆盖的下标（只保留落在块内的）
    idx = []
    for q in qa:
        nn = q + P
        m = (nn >= start) & (nn < end)
        k = (nn[m] - start) >> 1
        idx.append(k)
    print('  idx built (%.1fs)' % (time.time() - t0), flush=True)

    cnt = np.zeros(NK, dtype=np.int16)
    for k in idx:
        np.add.at(cnt, k, 1)
    unc = int((cnt == 0).sum())
    print('  initial uncovered %d / %d  (%.1fs)' % (unc, NK, time.time() - t0), flush=True)

    # 反向删除（贪心：先删覆盖最少的）
    alive = np.ones(len(qa), dtype=bool)
    if order == 'gain':
        seq = np.argsort([len(k) for k in idx])
    elif order == 'desc':
        seq = np.arange(len(qa) - 1, -1, -1)
    else:
        seq = np.arange(len(qa))
    removed = 0
    t1 = time.time()
    for n_i, i in enumerate(seq):
        k = idx[i]
        if k.size == 0:
            alive[i] = False
            removed += 1
            continue
        if (cnt[k] >= 2).all():
            np.add.at(cnt, k, -1)
            alive[i] = False
            removed += 1
        if (n_i + 1) % 5000 == 0:
            print('    %d/%d  removed %d  alive %d  (%.1fs)'
                  % (n_i + 1, len(qa), removed, alive.sum(), time.time() - t1), flush=True)

    # 补洞：numpy argsort 在不同平台可能有并列顺序差异，导致个别偶数丢覆盖。
    # 对每个 cnt==0 的位置，恢复一个已删除、能覆盖它的 q。
    holes = np.where(cnt <= 0)[0]
    if holes.size:
        # 反向索引：偶数下标 -> 覆盖它的 q 下标（升序，优先恢复小的）
        rev = {}
        for i, k in enumerate(idx):
            for h in k.tolist():
                rev.setdefault(h, []).append(i)
        for h in holes:
            cands = [i for i in rev.get(int(h), []) if not alive[i]]
            if not cands:
                raise RuntimeError('no restorable q for hole %d (block %d)' % (h, B))
            i = cands[0]
            alive[i] = True
            np.add.at(cnt, idx[i], 1)
        print('  restored %d q for holes' % holes.size, flush=True)

    Q = [qa[i] for i in range(len(qa)) if alive[i]]
    unc2 = int((cnt <= 0).sum())
    print('  after prune: |Q|=%d  removed=%d  uncovered=%d  (%.1fs)'
          % (len(Q), removed, unc2, time.time() - t1), flush=True)
    assert unc2 == 0, 'uncovered evens remain'

    recs, fail, M, pos = walk(Q, start, end)
    print('  walk: %d recs  fail=%s' % (len(recs), fail), flush=True)
    if recs:
        ds = [d for d, q in recs]
        print('  d: min %d max %d avg %.1f' % (min(ds), max(ds), sum(ds) / len(ds)))
        nb = len(recs) * 55.64
        print('  est %.1f KB hex-chars / %.1f KB bytes' % (nb / 4 / 1024, nb / 4 / 1024))

    json.dump({'B': B, 'start': start, 'end': end,
               'recs': [[d, q] for d, q in recs],
               'finalM': hex(M), 'finalpos': pos,
               'certs': {str(q): certs[q] for _, q in recs}},
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p2m_block_%d_walk23.json' % B), 'w', encoding='utf-8'))
    print('  saved (%.1fs)' % (time.time() - t0))


if __name__ == '__main__':
    main()
