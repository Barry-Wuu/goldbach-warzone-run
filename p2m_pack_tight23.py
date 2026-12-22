# -*- coding: utf-8 -*-
"""紧凑位布局打包：d13 + a1 + k2 + R20 + k*(f15 + e4)。
base 36 bit，pair 19 bit。旧布局 base40 + pair28。
"""
import sys, os, json, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2m_gen; importlib.reload(p2m_gen)
from p2m_gen import SPM3, EV

DMASK = 8191
FMASK = 32767
EMASK = 15
RMASK = 8388607
CHUNK_BITS = 4000


def pack_records(recs, certs, target=CHUNK_BITS):
    chunks, cur, cb = [], 0, 0
    for d, q in recs:
        c = certs[q]
        ps = c['ps']
        R = c['R']
        assert 0 <= d <= DMASK, (d, q)
        assert 0 <= R <= RMASK, (R, q)
        assert len(ps) <= 3
        v = 0
        v |= d
        v |= (c['a'] - 2) << 13
        v |= len(ps) << 14
        v |= R << 16
        sh = 39
        for f, e in ps:
            assert 0 <= f <= FMASK, (f, q)
            assert 0 <= e <= EMASK, (e, q)
            v |= f << sh
            v |= e << (sh + 15)
            sh += 19
        cur |= v << cb
        cb += sh
        if cb >= target:
            chunks.append(cur)
            cur, cb = 0, 0
    if cb:
        chunks.append(cur)
    return chunks


def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo


def decode_chunk(G):
    out = []
    while G > 1:
        d = G & DMASK
        a = 2 + ((G >> 13) & 1)
        k = (G >> 14) & 3
        R = (G >> 16) & RMASK
        pay = G >> 39
        ps = []
        for _ in range(k):
            f = pay & FMASK
            e = (pay >> 15) & EMASK
            ps.append((f, e))
            pay >>= 19
        out.append((d, a, R, ps))
        G >>= 39 + 19 * k
    return out


def main():
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 52900000
    D = json.load(open('p2m_block_%d_walk23.json' % B, encoding='utf-8'))
    start, end = D['start'], D['end']
    recs = [tuple(x) for x in D['recs']]
    certs = {int(k): v for k, v in D['certs'].items()}
    chunks = pack_records(recs, certs)
    print('block %d: %d recs, %d chunks, %.1f KB' %
          (B, len(recs), len(chunks), sum(c.bit_length() for c in chunks) / 8 / 1024))

    # 位级回归：解码后必须逐条等于原始 recs
    back = []
    for G in chunks:
        back.extend(decode_chunk(G))
    assert len(back) == len(recs), (len(back), len(recs))
    for i, ((d, a, R, ps), (d0, q0)) in enumerate(zip(back, recs)):
        c = certs[q0]
        assert d == d0 and a == c['a'] and R == c['R'] and [tuple(x) for x in ps] == [tuple(x) for x in c['ps']], (i, B)
    print('  decode roundtrip OK')

    # 必须与 p2m_block_cover_fast.py 的 walk() 起点一致（start-8190，非 8192）：
    # 8192 会让 q=start-3 的边界 d=8192 越过 DMASK=8191；-8191 为奇数不合 parity。
    # 2026-12-22 块 54992111（grp25_p5_k21605）实测。
    pos0 = start - 8190
    pos, M = pos0, 0
    for d, a, R, ps in back:
        q = pos + d - 3
        lo = start - pos if start >= pos else 0
        em = emask(d, lo)
        assert (M & em) == em, (B, pos, d)
        M = (M >> d) | SPM3
        pos = q + 3
    pe, Me = D['finalpos'], int(D['finalM'], 16)
    assert pos == pe and M == Me, (B, pos, pe, M == Me)
    print('  walk OK pe=%d' % pe)

    dfin = end - pe
    lo = start - pe if start >= pe else 0
    emf = emask(dfin, lo)
    assert (Me & emf) == emf
    print('  finOK gap=%d' % dfin)

    fuel = len(recs) + len(chunks) + 5
    json.dump({'B': B, 'start': start, 'end': end, 'pe': pe,
               'pos0': pos0, 'chunks': ['%x' % c for c in chunks],
               'finalM': hex(Me), 'fuel': fuel, 'steps': len(recs)},
              open('p2m_block_%d_packed.json' % B, 'w', encoding='utf-8'))


if __name__ == '__main__':
    main()
