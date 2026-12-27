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
try:  # sympy 慢；缺失时回退到纯 Python 快分解（分解唯一，结果逐字节一致）
    from sympy import isprime, factorint
except ImportError:
    from p2m_fastfactor import isprime, factorint

RMAX = 16777215         # 24-bit (模板 certOK 上限)
FMAX = 1000000000000000  # 旧管线遗留；证书约束见下方证书段 FR_LIMIT 等常量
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
# Lean 模板 certOK/fOK 语义（全部必须满足）：
#   1 <= R < 2^24；F = (q-1)/R；fr = F/prodP(ps) 及每个 f 均 <= FR_LIMIT=1000014128
#   （fOK 实际判定）；ps 每个 f < 2^23、e < 32、len(ps) <= 7；
#   q < (F+1)^2 即 F > R+1；Pocklington: a^(q-1)=1 且各因子 gcd=1。
F_LIMIT = 1000014128          # fOK 上限（fr 与 ps 里的 f 都受它约束）
R_LIMIT = RMAX                # certOK: R < 2^24
PS_F_LIMIT = 8388607          # 打包侧单 f 上限（23 bit）
NPS_LIMIT = 7                 # ps 最大对数
E_LIMIT = 31                  # ps 指数上限
WITNESSES = (2, 3, 5, 7, 11, 13)

# ---- 各档的 PR 层下界（f >= 该值时 fpool 落到 PR，gcd 要拿几十万素数的乘积）----
# 与各模板的 fpool 分层一一对应（值 = 最后一层 cond 的 Nat.blt 阈值）：
#   ext2  (Nat.blt f 36864)  (Nat.factorial 191) PR
#   ext4  (Nat.blt f 77841)  (Nat.factorial 278) PR
#   ext5  (Nat.blt f 114244) (Nat.factorial 337) PR
#   ext6  (Nat.blt f 124609) (Nat.factorial 352) PR   <- 平台定义 Def_RSFrame_lib
#   ext7  (Nat.blt f 158404) (Nat.factorial 397) PR
#   ext8  (Nat.blt f 436921) (Nat.factorial 660) PR
# 每一档都有 PR 下界 > 池上界（36747/77383/114031/124200/157701/436000），
# 也就是说「PR 层里且 <= 池上界」这一小段恒为空 —— 小 fr（落阶乘层）永远合法。
POOL_TIERS = {
    1000014128: (31684, 31622),    # c0028/default 模板（fOK 上界 1000014128）
    1350048048: (36864, 36742),    # ext2
    1773504768: (42436, 42112),    # ext3
    5988283455: (77841, 77383),    # ext4
    5988285455: (77841, 77383),    # ext4（plan 里写的那个）
    13003297023: (114244, 114031),  # ext5
    15425888400: (124609, 124200),  # ext6 <- 平台定义 Def_RSFrame_lib
    24869920803: (158404, 157701),  # ext7
    190096872000: (436921, 436000),  # ext8
}


def fr_ok(fr, f_limit):
    """fr 是否满足 Lean 侧 fOK(fr)（certOK 里 fOK fr && ps.all fOK）。

    Lean 侧（各 p2m_tpl_ext*.lean 的定义原文）：
      def fpool f := cond (f < 9) 2! (cond (f < 81) 8! (cond (f < 6561) 80!
                            (cond (f < T) k! PR)))          <- T 是该档 PR 层下界
      def fOK f  := f == 2 || (2 <= f && f <= F_LIMIT && gcd(f, fpool f) == 1)

    对**素数** fr：
      * fr 落在阶乘层（fr < T）时 fpool = k!，而 k < T <= fr -> gcd(fr, k!) = 1；
      * fr 落在 PR 层（fr >= T）时 fr >= T > 池上界 -> fr 不在池里 -> gcd = 1。
    每一档都满足 T > 池上界（见 POOL_TIERS），所以
    **任何 <= F_LIMIT 的素数都满足 fOK**。

    2026-12-27 修（part_11 grp12 k1994 卡死，洞块 60479867）：
    老代码额外要求 fr > 池上界（'fr 必须是池外的素数'），把阶乘层里合法的
    小 fr 全判废 —— 60479867 唯一可用的证书 fr=34361（落在 205! 层，
    gcd(34361,205!)=1，在 ext6 下完全合法）被判废 -> 证书池缺 q -> 覆盖洞
    -> 半节点 h1 永远证不出，ext4->ext5->ext7->ext8 的升级阶梯也注定失败
    （池越扩越大、fr 窗口越挤）。新口径只保留「fr <= F_LIMIT」。
    """
    if fr == 2:
        return True
    if fr > f_limit:
        return False
    tier = POOL_TIERS.get(int(f_limit))
    if tier is None:
        # 未知档位：保守回退老口径（fr 必须在池外），避免静默放宽。
        return fr > math.isqrt(int(f_limit) + 1) - 1
    pr_min, pool_max = tier
    if fr < pr_min:
        return True          # 阶乘层：fpool = k!，素数 fr > k -> 互素
    return fr > pool_max     # PR 层：fr >= pr_min > pool_max -> 不在池里


def build_ps_fac(fac, FMAX2=8388607):
    """fac: [(p,e)] 降序，∏ p^e = F。返回 (fr, prodP) 或 None。

    Lean 侧 certOK 要求：
      F = prodP(ps) * fr，fr 素数（fOK 上限 1e9）；
      ps 里每个 f <= 8388607（23 bit 打包）；len(ps) <= 7。
    """
    cands = []
    for i, (p, e) in enumerate(fac):
        if e != 1:
            continue
        rest = fac[:i] + fac[i + 1:]
        if len(rest) > NPS_LIMIT:
            continue
        if any(rp > FMAX2 for rp, _ in rest):
            continue
        cands.append((p, rest))
    if cands:
        # 优先 rest 最少（打包 k 位最省），同数取 fr 最大
        cands.sort(key=lambda x: (len(x[1]), -x[0]))
        return cands[0]
    # 全部 e >= 2：取 fac[0]，fr = p0，prodP = [(p0, e0-1)] + fac[1:]
    p0, e0 = fac[0]
    rest = [(p0, e0 - 1)] + fac[1:]
    if len(rest) <= NPS_LIMIT and all(rp <= FMAX2 for rp, _ in rest) and e0 >= 1:
        return (p0, rest)
    return None


def make_cert(q, verify=True):
    """为素数 q 生成 (R, ps, fr)。成功返回 dict，失败返回 None。

    约束（Lean certOK/fOK/打包共同决定）：
      1 <= R <= R_LIMIT=2^24-1；F = n/R 整除；F > R+1（即 q<(F+1)^2）；
      fr = F/prodP <= F_LIMIT=1000014128 且 fr 素（由构造保证）；
      ps 每个 f <= 8388607（23bit）、e <= 31、len(ps) <= 7。
    F 无独立上界（fr<=1e9 由 fr 是 F 的真因子保证，F 可到 1e9*P）。
    DFS 枚举 F 的因子组合，升序取第一个全约束通过的。
    """
    n = q - 1
    if n <= 0:
        return None
    lo_F = n // R_LIMIT + 1
    # F > R+1 = n/F+1 ⇒ F^2 - F - n > 0 ⇒ F > (1+sqrt(1+4n))/2
    fmin = (1 + math.isqrt(1 + 4 * n)) // 2 + 1
    lo_F = max(lo_F, fmin)
    try:
        f = factorint(n)
    except Exception:
        return None
    if not f:
        return None
    items = sorted(f.items(), key=lambda kv: -kv[0])   # 素因子降序

    cands = []           # 全部 F > lo_F 的因子组合（F <= n 自然封顶）
    def dfs(idx, cur, used, chosen):
        if cur > lo_F:
            cands.append((cur, list(chosen)))
        if idx >= len(items) or used >= NPS_LIMIT:
            return
        p, e = items[idx]
        for fe in range(e, -1, -1):
            v = cur * (p ** fe)
            if v > n // 1:  # 不可能超；防溢出
                continue
            nu = used + (1 if fe else 0)
            if nu > NPS_LIMIT:
                continue
            chosen.append((p, fe))
            dfs(idx + 1, v, nu, chosen)
            chosen.pop()
    dfs(0, 1, 0, [])
    # 对每个 F 算 build_ps_fac 后的 rest 长度，全局取 (nps 最小, F 最小)。
    # 单 F 的 build_ps_fac 无法降对数（fr 换位不改变 distinct-prime 数），
    # 必须跨 F 选择。e.g. F=2*3^2*7*59*1097 有 5 个素因子，怎么拆都 4 对；
    # 换 F=2*3*2162263 就只有 2 对。
    scored = []
    for F, fac in cands:
        built = build_ps_fac([(p, e) for (p, e) in fac if e > 0])
        if built is None:
            continue
        scored.append((len(built[1]), F, fac))
    scored.sort(key=lambda t: (t[0], t[1]))
    for nps, F, fac in scored:
        R = n // F
        if R < 1 or R > R_LIMIT or n % F:
            continue
        built = build_ps_fac([(p, e) for (p, e) in fac if e > 0])
        if built is None:
            continue
        fr, prodP = built
        P = 1
        for (fp, ep) in prodP:
            P *= fp ** ep
        if F % P or F // P != fr:
            continue
        if fr > F_LIMIT:
            continue
        # fr 必须满足 Lean 侧 fOK(fr) —— 见 fr_ok() 的推导。
        # （2026-12-27 修：老口径要求 fr > 池上界，过严，见 fr_ok 注释。）
        if not fr_ok(fr, F_LIMIT):
            continue
        bad = False
        for (fp, ep) in prodP:
            if fp > PS_F_LIMIT or ep > E_LIMIT:
                bad = True
                break
        if bad:
            continue
        if verify:
            y = None
            for a in WITNESSES:
                ya = pow(a, R, q)
                if pow(ya, F, q) != 1:
                    continue
                if gcd(pow(ya, F // fr, q) + q - 1, q) != 1:
                    continue
                okpc = True
                for (fp, ep) in prodP:
                    if gcd(pow(ya, F // fp, q) + q - 1, q) != 1:
                        okpc = False
                        break
                if okpc:
                    y = a
                    break
            if y is None:
                continue
        return dict(R=R, ps=prodP, fr=fr, F=F, a=y if verify else 2)
    return None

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
