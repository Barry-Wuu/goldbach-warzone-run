# -*- coding: utf-8 -*-
"""Richstein 块证书（紧凑布局 R23/f15/a1+k2）+ 完备 make_cert。
输出 p2m_block_<B>_walk23.json（与 CI 的 cover23 路径兼容，改用完备份真器）。
"""
import sys, os, json, time
from math import isqrt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2m_gen
from p2m_gen import (make_cert, seg_primes, base_primes, factorize_range,
                     factorint, PSMALL_MAX, SPM3, EV)

# 紧凑模式：R<2^23，f<=2^15-1，e<=15，nps<=3，witness a=2
p2m_gen.R_LIMIT = (1 << 23) - 1
p2m_gen.PS_F_LIMIT = 32767
p2m_gen.NPS_LIMIT = 3
p2m_gen.E_LIMIT = 15
p2m_gen.WITNESSES = (2, 3)
# 扩展 fOK 上限（需配合 p2m_tpl_ext.lean 框架）
if os.environ.get('P2M_EXT_FOK'):
    p2m_gen.F_LIMIT = int(os.environ['P2M_EXT_FOK'])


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
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 52900400
    start = B * 1000000
    end = (B + 1) * 1000000
    span = end - start
    NK = span // 2
    t0 = time.time()
    print('block b=%d [%d,%d)' % (B, start, end), flush=True)

    _bound = int(end ** 0.5) + 2
    base = base_primes(_bound)
    primes = seg_primes(start - 10000, end - 1, base)
    # 批量分解：倍数筛一次算完所有 q-1 的分解（见 cover_fast 版注释）。
    ns = [q - 1 for q in primes]
    if ns and _bound >= isqrt(max(ns)):
        facs = factorize_range(ns, base)
    else:
        facs = [factorint(n) for n in ns]
    certs = {}
    for q, f in zip(primes, facs):
        c = make_cert(q, fac=f)
        if c and c['R'] < (1 << 23):
            certs[q] = c
    qa = sorted(certs)
    print('  primes %d | cert %d (%.1fs)' % (len(primes), len(qa), time.time() - t0), flush=True)

    P = np.array([p for p in seg_primes(3, PSMALL_MAX, base_primes(100))
                  if p % 2 == 1 and p >= 3], dtype=np.int64)
    idx = []
    for q in qa:
        nn = q + P
        m = (nn >= start) & (nn < end)
        idx.append((nn[m] - start) >> 1)

    cnt = np.zeros(NK, dtype=np.int16)
    for k in idx:
        cnt[k] += 1          # k 内部无重复，花式索引等价且快 16 倍（见 cover_fast 版注释）
    alive = np.ones(len(qa), dtype=bool)
    seq = np.argsort([len(k) for k in idx])
    removed = 0
    t1 = time.time()
    for n_i, i in enumerate(seq):
        k = idx[i]
        if k.size == 0:
            alive[i] = False
            removed += 1
            continue
        if (cnt[k] >= 2).all():
            cnt[k] -= 1
            alive[i] = False
            removed += 1

    holes = np.where(cnt <= 0)[0]
    if holes.size:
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
            cnt[idx[i]] += 1

    Q = [qa[i] for i in range(len(qa)) if alive[i]]
    print('  after prune: |Q|=%d removed=%d uncovered=%d' %
          (len(Q), removed, int((cnt <= 0).sum())), flush=True)
    assert int((cnt <= 0).sum()) == 0

    recs, fail, M, pos = walk(Q, start, end)
    print('  walk: %d recs fail=%s' % (len(recs), fail), flush=True)
    if fail:
        raise RuntimeError('walk failed: %s' % fail)

    out = 'p2m_block_%d_walk23.json' % B
    json.dump({'B': B, 'start': start, 'end': end,
               'recs': [[d, q] for d, q in recs],
               'finalM': hex(M), 'finalpos': pos,
               'certs': {str(q): certs[q] for _, q in recs}},
              open(out, 'w', encoding='utf-8'))
    print('  saved (%.1fs)' % (time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
