# -*- coding: utf-8 -*-
"""left2solve/prove2me Richstein c-group 证书生成器。

机制（已由 p2m_seg_sim.py 在模板 p2m_tpl_c0028.lean 上 10/10 块回归验证）：
  walk:  pos0 = start-8192, M0 = 0
         每步选一个素数 q，d = q-pos+3，q = pos+d-3，
         要求 emask(d, lo) ⊆ M（lo = max(0, start-pos)），
         之后 pos += d, M = (M>>d) | SPM3，
         新覆盖来自 q + {p : p 素数, 3<=p<=5569}。
  证书:  q-1 = R * F,  R <= 8388607 (23bit),  F = prodP(ps) * fr,
         fr 与每个 f 素数且 <= 1e9,  且 q < (F+1)^2 (即 R < F+2)。
         等价于：q-1 的最大素因子幂 p1^e1 落在 [n/8388607, 1e9]。
"""
import sys, json, math, time, os
from math import gcd
from sympy import isprime, factorint

RMAX = 8388607          # 23-bit
FMAX = 1000014128       # fOK 上限
PSMALL_MAX = 5569
EV_BITS = 32768

# ---------------- 段筛 ----------------
def base_primes(n):
    """返回 <= n 的素数列表。"""
    sieve = bytearray([1]) * (n + 1)
    sieve[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i:: i] = bytearray(len(range(i * i, n + 1, i)))
    return [i for i in range(n + 1) if sieve[i]]

def seg_primes(lo, hi, bases):
    """返回 [lo, hi] 内的素数（含端点）。"""
    if hi < lo:
        return []
    n = hi - lo + 1
    flag = bytearray([1]) * n
    for p in bases:
        if p * p > hi:
            break
        start = max(p * p, ((lo + p - 1) // p) * p)
        if start > hi:
            continue
        flag[start - lo:: p] = bytearray(len(range(start - lo, n, p)))
    out = [lo + i for i in range(n) if flag[i]]
    if lo == 2 and 2 not in out:
        out.insert(0, 2)
    return out

# ---------------- SPM3 / EV ----------------
def build_SPM3():
    m = 0
    for i in range(5570):
        p = i + 3
        if 3 <= p <= PSMALL_MAX and isprime(p):
            m |= 1 << i
    return m

def build_EV():
    e = 1
    j = 0
    while True:
        e |= e << (2 ** (j + 1))
        j += 1
        if 2 ** (j + 1) > EV_BITS:
            break
    return e & ((1 << EV_BITS) - 1)

SPM3 = build_SPM3()
EV = build_EV()
EVEN_MASK = sum(1 << i for i in range(0, 5567, 2))   # M 有效范围内的偶数位

# ---------------- 证书 ----------------
def build_ps_fac(fac, FMAX2=8388607):
    """fac: [(p,e)] 降序，∏ p^e = F。返回 (fr, prodP) 或 None。

    Lean 侧 certOK 要求：
      F = prodP(ps) * fr，fr 素数（fOK 上限 1e9）；
      ps 里每个 f <= 8388607（23 bit 打包）；len(ps) <= 3。
    """
    cands = []
    for i, (p, e) in enumerate(fac):
        if e != 1:
            continue
        rest = fac[:i] + fac[i + 1:]
        if len(rest) > 3:
            continue
        if any(rp > FMAX2 for rp, _ in rest):
            continue
        cands.append((p, rest))
    if cands:
        cands.sort(key=lambda x: -x[0])
        return cands[0]
    # 全部 e >= 2：取 fac[0]，fr = p0，prodP = [(p0, e0-1)] + fac[1:]
    p0, e0 = fac[0]
    rest = [(p0, e0 - 1)] + fac[1:]
    if len(rest) <= 3 and all(rp <= FMAX2 for rp, _ in rest) and e0 >= 1:
        return (p0, rest)
    return None


def make_cert(q, verify=True):
    """为素数 q 生成 (R, ps, fr)。成功返回 dict，失败返回 None。"""
    n = q - 1
    if n <= 0:
        return None
    lo_F = n // RMAX + 1
    try:
        f = factorint(n)
    except Exception:
        return None
    if not f:
        return None
    items = sorted(f.items(), key=lambda kv: -kv[0])   # 素因子降序

    best = None
    def dfs(idx, cur, used, chosen):
        nonlocal best
        if best is not None:
            return
        if cur >= lo_F:
            best = (cur, list(chosen))
            return
        if idx >= len(items) or used >= 4:
            return
        p, e = items[idx]
        for fe in range(e, -1, -1):
            v = cur * (p ** fe)
            if v > FMAX:
                continue
            nu = used + (1 if fe else 0)
            if nu > 4:
                continue
            chosen.append((p, fe))
            dfs(idx + 1, v, nu, chosen)
            chosen.pop()
            if best is not None:
                return
    dfs(0, 1, 0, [])
    if best is None:
        return None
    F, fac = best
    if F > FMAX or F < lo_F:
        return None
    R = n // F
    if R < 1 or R > RMAX or n % F:
        return None
    if F <= R + 1:                 # 需要 q < (F+1)^2
        return None
    fac = [(p, e) for (p, e) in fac if e > 0]
    if not fac:
        return None
    built = build_ps_fac(fac)
    if built is None:
        return None
    fr, prodP = built
    P = 1
    for (fp, ep) in prodP:
        P *= fp ** ep
    if F % P or F // P != fr:
        return None
    if fr > FMAX:
        return None
    for (fp, ep) in prodP:
        if fp > FMAX or fp > 8388607 or ep > 31:
            return None
    if verify:
        # Pocklington 全检查：a^(q-1)=1 且对每个素因子 r 有 gcd(a^((q-1)/r)-1,q)=1
        a = 2
        y = pow(a, R, q)
        if pow(y, F, q) != 1:
            return None
        if gcd(pow(y, F // fr, q) + q - 1, q) != 1:
            return None
        for (fp, ep) in prodP:
            if gcd(pow(y, F // fp, q) + q - 1, q) != 1:
                return None
    return dict(R=R, ps=prodP, fr=fr, F=F, a=2)

# ---------------- walk ----------------
class Walker:
    def __init__(self, start, end, qlist):
        self.start = start
        self.end = end
        self.qlist = qlist
        self.i = 0

    def d_max(self, M, lo):
        """M 的 [lo, d) 内偶数位全为 1 的最大 d（同时 d<=5567）。"""
        miss = ~M & EVEN_MASK
        x = miss >> lo
        if x == 0:
            return 5567
        return min(5567, lo + (x & -x).bit_length() - 1)

    def mask_ok(self, M, d, lo):
        if d > 32768:
            return False
        # emask(d,lo) ⊆ M
        em = ((EV % (1 << d)) >> lo) << lo
        return (M & em) == em

    def run(self):
        start = self.start
        pos = start - 8192
        M = 0
        recs = []
        last_q = None
        guard = 0
        while pos < self.end:
            guard += 1
            if guard > 400000:
                raise RuntimeError('walk did not terminate')
            lo = start - pos if start >= pos else 0
            dmx = self.d_max(M, lo)
            # 候选 q：区间 [pos, pos-3+dmx] 内的素数（降序）
            hi_q = pos - 3 + dmx
            cand = []
            j = self.i
            while j < len(self.qlist) and self.qlist[j] <= hi_q:
                cand.append(self.qlist[j]); j += 1
            if not cand:
                raise RuntimeError('no candidate q at pos=%d dmx=%d' % (pos, dmx))
            chosen = None
            for q in reversed(cand):
                if q < pos or (last_q is not None and q <= last_q):
                    continue
                d = q - pos + 3
                if d < 3 or d > 32768:
                    continue
                if not self.mask_ok(M, d, lo):
                    continue
                M2 = (M >> d) | SPM3
                pos2 = q + 3
                lo2 = start - pos2 if start >= pos2 else 0
                dmx2 = self.d_max(M2, lo2)
                # 前瞻：存在 q2 > q 且 mask_ok
                hi2 = pos2 - 3 + dmx2
                k = j
                ok2 = False
                while k < len(self.qlist) and self.qlist[k] <= hi2:
                    q2 = self.qlist[k]
                    d2 = q2 - pos2 + 3
                    if d2 >= 3 and d2 <= 32768 and self.mask_ok(M2, d2, lo2):
                        ok2 = True
                        break
                    k += 1
                if ok2:
                    chosen = (q, d, M2, pos2, k)
                    break
            if chosen is None:
                # 退一步：取最小可行 d
                found = None
                for q in cand:
                    if q < pos or (last_q is not None and q <= last_q):
                        continue
                    d = q - pos + 3
                    if d >= 3 and self.mask_ok(M, d, lo):
                        found = q; break
                if found is None:
                    raise RuntimeError('stuck at pos=%d' % pos)
                q = found; d = q - pos + 3
                M2 = (M >> d) | SPM3; pos2 = q + 3
                k = j
                chosen = (q, d, M2, pos2, k)
            q, d, M2, pos2, k = chosen
            recs.append((d, q))
            self.i = k
            last_q = q
            M = M2
            pos = pos2
        return recs, pos, M

# ---------------- 打包 ----------------
def pack_records(recs, certs, target_bits=2000):
    """把 (d, q) 记录打包成 Lean 的 List Nat。

    每个 chunk 必须以「完整记录」为单位切分，使 chunk 末尾 G = 0
    （seg 用 `Nat.ble G 1` 判定组结束并跳过该 chunk）。
    """
    chunks = []
    cur = 0
    cur_bits = 0

    def put(val, width, base):
        return (val & ((1 << width) - 1)) << base

    for d, q in recs:
        c = certs[q]
        k = len(c['ps'])
        val = 0
        off = 0
        val |= put(d, 14, off); off += 14
        val |= put(c['a'] - 2, 1, off); off += 1
        val |= put(k, 2, off); off += 2
        val |= put(c['R'], 23, off); off += 23
        for (f, e) in c['ps']:
            val |= put(f, 23, off); off += 23
            val |= put(e, 5, off); off += 5
        cur |= val << cur_bits
        cur_bits += off
        if cur_bits >= target_bits:
            chunks.append(cur)
            cur = 0
            cur_bits = 0
    if cur_bits or not chunks:
        chunks.append(cur)
    return chunks

if __name__ == '__main__':
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 150000000
    start = B * 1000000
    end = min(4 * 10 ** 14, (B + 1) * 1000000)
    t0 = time.time()
    print('block b=%d  [%d, %d)' % (B, start, end))
    lim = int(math.isqrt(end)) + 2
    bases = base_primes(lim)
    print('  base primes <= %d : %d  (%.1fs)' % (lim, len(bases), time.time() - t0))
    ps = seg_primes(start - 8192, end - 1, bases)
    print('  primes in range: %d  (%.1fs)' % (len(ps), time.time() - t0))
    json.dump({'B': B, 'start': start, 'end': end,
               'primes': ps}, open('p2m_block_%d_primes.json' % B, 'w'))
    print('  saved primes json')
