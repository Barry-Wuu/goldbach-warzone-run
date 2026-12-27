# -*- coding: utf-8 -*-
"""Richstein 块证书（紧凑布局 R23/f15/a1+k2）+ 完备 make_cert（快速因子分解版）。
输出 p2m_block_<B>_walk23.json（与 CI 的 cover23 路径兼容，改用完备份真器）。
"""
import sys, os, json, time
from math import isqrt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2m_gen_fast as p2m_gen
from p2m_gen import (make_cert, seg_primes, base_primes, factorize_range,
                     factorint, PSMALL_MAX, SPM3, EV)

# 紧凑模式：R<2^23，f<=2^15-1，e<=15，nps<=3，witness a=2
#
# 2026-12-19 修（同一个 bug 的两处）：
#   1) 这里的 p2m_gen 其实是 p2m_gen_fast 模块（上面 import p2m_gen_fast as p2m_gen），
#      而真正生成证书的 p2m_gen_fast._make_cert 读的是 **p2m_gen 模块**的常量
#      （_g.R_LIMIT / _g.PS_F_LIMIT / _g.NPS_LIMIT / _g.E_LIMIT / _g.WITNESSES / _g.F_LIMIT）。
#      所以紧凑约束与宽池上限全都设错了模块 —— 宽池形同虚设，
#      而且生成器还能吐出打包器（p2m_pack_tight23.py）会 assert 失败的证书。
#   2) 约束必须和打包器完全一致，否则 pack 阶段直接 assert。
import p2m_gen as _real
_real.R_LIMIT = (1 << 23) - 1
_real.PS_F_LIMIT = 32767
_real.NPS_LIMIT = 3
_real.E_LIMIT = 15
_real.WITNESSES = (2, 3)
p2m_gen.R_LIMIT = _real.R_LIMIT
p2m_gen.PS_F_LIMIT = _real.PS_F_LIMIT
p2m_gen.NPS_LIMIT = _real.NPS_LIMIT
p2m_gen.E_LIMIT = _real.E_LIMIT
p2m_gen.WITNESSES = _real.WITNESSES
# 扩展 fOK 上限（需配合 p2m_tpl_ext*.lean 框架）。
if os.environ.get('P2M_EXT_FOK'):
    _real.F_LIMIT = int(os.environ['P2M_EXT_FOK'])
    p2m_gen.F_LIMIT = _real.F_LIMIT


def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo


def walk(Q, start, end):
    # 起始偏移 = start-8190（偶数，满足 Lean Inv 的 pos%2=0；且 q=start-3 时
    # d=q-pos+3=8190 不越过 13 位掩码 DMASK=8191）。必须与 emit 里 blockOK 的
    # `RSFrame.seg ... (b - 8190) 0 ...` 严格一致（2026-12-22：先改成 -8191 与
    # Lean 侧 -8192 错位，导致 block 全 CE；-8191 还是奇数，inv_init 也过不了）。
    pos = start - 8190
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

    # 基准素数表：同一 chunk 里 20 个块的 sqrt 界只差 ±1，
    # 允许用 P2M_BASE_BOUND 传入整 chunk 的最大界（是超集，筛法结果不变），
    # 省掉每块重算一次 ~7.2e6 的素数表（实测约 1.4s/块）。
    _bb = os.environ.get('P2M_BASE_BOUND')
    _bound = int(_bb) if _bb else int(end ** 0.5) + 2
    base = base_primes(_bound)
    primes = seg_primes(start - 10000, end - 1, base)
    # 批量分解（2026-12-28）：同一块所有 q-1 落在连续区间里，用「倍数筛」
    # 一次算完，比逐个 factorint（试除 + Pollard rho）快 ~10 倍。
    # 前提：素数表覆盖 isqrt(max(q-1))，这样试除完的余数必为 1 或素数。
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
        # 花式索引就够，不必用 np.add.at：k 内部**无重复**（q、p 都是奇素数 ->
        # q+p 是互不相同的偶数 -> >>1 互不相同），所以 cnt[k] += 1 与
        # np.add.at(cnt, k, 1) 等价，但快 16 倍（np.add.at 是 ufunc.at 的慢路径）。
        # 2026-12-28 实测（块 60513400，22,747 个 q、Σ|k| = 16.5M）：
        #   计数 1.222s -> 0.073s，剪枝 1.172s -> 0.163s，整块 13.6s -> 11.4s。
        cnt[k] += 1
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
            cnt[k] -= 1          # 同上：k 内部无重复，花式索引即可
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
            cnt[idx[i]] += 1     # 同上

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
