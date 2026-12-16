# -*- coding: utf-8 -*-
"""seg/stepOK/certOK 的位级 Python 模拟器。

用途：重放模板 p2m_tpl_c0028.lean 的 D0..D9，验证 seg=True 且终态 pos/M 匹配，
以此证明对打包机制的理解无误；随后用于生成新块记录。
"""
import re, json, math
from math import gcd
from sympy import isprime

# ---------- 常量 ----------
SPM3_BITS = 5570            # mkSPM 5570 0
SMALL_PRIME_MAX = 5569
EV_BITS = 32768             # ev 14 -> 2^15

def build_SPM3():
    m = 0
    for i in range(SPM3_BITS):
        p = i + 3
        if 3 <= p <= SMALL_PRIME_MAX and isprime(p):
            m |= (1 << i)
    return m

def build_EV():
    e = 1
    j = 0
    while True:
        e = e | (e << (2 ** (j + 1)))
        j += 1
        if 2 ** (j + 1) > EV_BITS:
            break
    return e & ((1 << EV_BITS) - 1)

SPM3 = build_SPM3()
EV = build_EV()

def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo

def prodP(ps):
    r = 1
    for f, e in ps:
        r *= f ** e
    return r

def fOK(f):
    # 语义: f==2 或 (2<=f<=1000014128 且与 primorial(31623) 互素) -> 素数
    if f == 2:
        return True
    if not (2 <= f <= 1000014128):
        return False
    if f < 9:
        return gcd(f, 2) == 1
    if f < 81:
        return gcd(f, math.factorial(8)) == 1
    if f < 6561:
        return gcd(f, math.factorial(80)) == 1
    if f < 31684:
        return gcd(f, math.factorial(177)) == 1
    # PR = primorial(31623)
    return gcd(f, PRIMORIAL_31623) == 1

def _primorial(n):
    r = 1
    for p in range(2, n + 1):
        if isprime(p):
            r *= p
    return r

PRIMORIAL_31623 = None

def _init_primorial():
    global PRIMORIAL_31623
    if PRIMORIAL_31623 is None:
        PRIMORIAL_31623 = _primorial(31623)
    return PRIMORIAL_31623

def zOK(q, y, F, f):
    return gcd((pow(y, F // f, q) + q - 1), q) == 1

def certOK(q, a, R, ps):
    if not (1 <= R < 16777216): return False, 'R range'
    if not (q < 281474976710656): return False, 'q 2^48'
    if (q - 1) % R: return False, 'R | q-1'
    F = (q - 1) // R
    if R * F + 1 != q: return False, 'RF+1'
    P = prodP(ps)
    if P * (F // P) != F: return False, 'P|F'
    if not (q < (F + 1) * (F + 1)): return False, 'q<(F+1)^2'
    fr = F // P
    if not fOK(fr): return False, 'fOK fr'
    for f, e in ps:
        if not fOK(f): return False, 'fOK ps'
    y = pow(a, R, q)
    if pow(y, F, q) != 1: return False, 'a^(q-1)!=1'
    if not zOK(q, y, F, fr): return False, 'zOK fr'
    for f, e in ps:
        if not zOK(q, y, F, f): return False, 'zOK ps'
    return True, 'ok'

def stepOK(start, pos, M, d, q, a, R, ps):
    if not (3 <= pos + d): return False, '3<=pos+d'
    if not (d <= 32768): return False, 'd<=32768'
    lo = start - pos if start >= pos else 0
    em = emask(d, lo)
    if (M & em) != em: return False, 'mask'
    if q % 2 != 1: return False, 'q odd'
    ok, why = certOK(q, a, R, ps)
    return ok, why

def decode_chunk(G):
    recs = []
    while True:
        if G <= 1:
            return recs
        d = G & 16383
        a = 2 + ((G >> 14) & 1)
        k = (G >> 15) & 3
        R = (G >> 17) & 8388607
        payload = G >> 40
        pairs = []
        for _ in range(k):
            f = payload & 8388607
            e = (payload >> 23) & 31
            pairs.append((f, e))
            payload >>= 28
        recs.append((d, a, R, pairs))
        G = G >> (40 + 28 * k)

def seg(start, pe, Me, pos, M, chunks, fuel, trace=None, maxtrace=12):
    """chunks: List[int]。返回 (ok, final_pos, final_M, steps)。"""
    l = list(chunks)
    steps = 0
    ntrace = 0
    while fuel > 0:
        if not l:
            return (pos == pe and M == Me), pos, M, steps
        G = l[0]
        if G <= 1:
            l = l[1:]
            continue
        d = G & 16383
        a = 2 + ((G >> 14) & 1)
        k = (G >> 15) & 3
        R = (G >> 17) & 8388607
        payload = G >> 40
        pairs = []
        for _ in range(k):
            f = payload & 8388607
            e = (payload >> 23) & 31
            pairs.append((f, e))
            payload >>= 28
        q = pos + d - 3
        if trace is not None and ntrace < maxtrace:
            F = (q - 1) // R if (q - 1) % R == 0 else None
            trace.append(dict(step=steps, pos=pos, d=d, q=q, a=a, R=R, pairs=pairs,
                               F=F, Fprime=(isprime(F) if F else None),
                               Mbits=M.bit_length()))
            ntrace += 1
        ok, why = stepOK(start, pos, M, d, q, a, R, pairs)
        if not ok:
            return False, pos, M, steps, why
        pos = pos + d
        M = (M >> d) | SPM3
        l[0] = G >> (40 + 28 * k)
        fuel -= 1
        steps += 1
    if not l:
        return (pos == pe and M == Me), pos, M, steps
    return False, pos, M, steps, 'fuel exhausted, l left=%d' % len(l)


if __name__ == '__main__':
    import sys
    print('building primorial(31623) ...')
    PRIMORIAL_31623 = _primorial(31623)
    print('  bits', PRIMORIAL_31623.bit_length())
    print('SPM3 bits', SPM3.bit_length(), 'EV bits', EV.bit_length())

    SRC = r'p2m_tpl_c0028.lean'
    LINES = open(SRC, encoding='utf-8').read().split('\n')
    defs = {}
    i = 0
    while i < len(LINES):
        m = re.match(r'\s*def (D\d+)\s*:\s*List Nat\s*:=\s*\[', LINES[i])
        if m:
            name = m.group(1); body = LINES[i][m.end():]; j = i
            while ']' not in body:
                j += 1; body += '\n' + LINES[j]
            body = body[:body.rindex(']') + 1]
            defs[name] = [int(v, 16) for v in re.findall(r'0x[0-9a-fA-F]+', body)]
            i = j + 1; continue
        i += 1

    # S0..S9 / F 参数
    thm = {}
    for ln in LINES:
        m = re.match(r'\s*theorem (S\d+|F)\s*:\s*(.*)$', ln)
        if m: thm[m.group(1)] = m.group(2)

    print()
    print('=== 重放 S0..S9 ===')
    allok = True
    for idx in range(10):
        s = thm['S%d' % idx]
        m = re.search(r'RSFrame\.seg\s+(\d+)\s+(\d+)\s+(0x[0-9a-fA-F]+)\s+(\d+)\s+(0x[0-9a-fA-F]+)\s+(D\d+)\s+(\d+)', s)
        start, pe, Me, pos, M, dn, fuel = (int(m.group(1)), int(m.group(2)), int(m.group(3), 16),
                                           int(m.group(4)), int(m.group(5), 16), m.group(6), int(m.group(7)))
        tr = []
        res = seg(start, pe, Me, pos, M, defs[dn], fuel, trace=tr, maxtrace=6 if idx == 0 else 0)
        ok = res[0]
        if not ok: allok = False
        print('  S%d ok=%s  endpos=%s (期望 %d)  Mbits=%s  steps=%s  %s' % (
            idx, ok, res[1], pe, res[2].bit_length(), res[3], '' if ok else res[4]))
        if idx == 0:
            print('    --- 前 6 步 trace ---')
            for t in tr:
                print('    step=%(step)d pos=%(pos)d d=%(d)d q=%(q)d a=%(a)d R=%(R)d '
                      'pairs=%(pairs)s F=%(F)s Fprime=%(Fprime)s' % t)
    print()
    print('ALL SEG OK =', allok)
