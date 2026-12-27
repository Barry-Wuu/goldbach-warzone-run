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
from operator import itemgetter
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
    """返回 <= n 的素数列表。

    2026-12-28 提速：原来最后那步 [i for i in range(n+1) if sieve[i]]
    是纯 Python 循环，n=7.78e6 时要 ~1.0 s（列表推导式扫 780 万个元素），
    而整块证书时间里 base_primes 要被调用 20 次（每块一个进程）。
    改成 numpy 的 flatnonzero + tolist（C 级扫描），同样的素数列表，
    实测 1.4 s -> 0.35 s/次。没装 numpy 时退回原纯 Python 路径。
    """
    sieve = bytearray([1]) * (n + 1)
    sieve[0:2] = b'\x00\x00'
    for i in range(2, int(n ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i:: i] = bytearray(len(range(i * i, n + 1, i)))
    try:
        import numpy as _np
    except ImportError:
        _np = None
    if _np is not None:
        return _np.flatnonzero(_np.frombuffer(sieve, dtype=_np.uint8)).tolist()
    return [i for i in range(n + 1) if sieve[i]]


def factorize_range(ns, primes):
    """批量分解：把 ns 里每个数都分解成 {素数: 指数}。

    与逐个 p2m_fastfactor.factorint 等价（分解唯一），但快得多：
    逐个分解要试除 ~170 个素数再对余数跑 Pollard rho，单块 3.2 万个数
    实测 5.8 s；而这批数**落在同一个连续区间**里（同一块的 q-1），
    可以改用「倍数筛」：对每个素数 p，只遍历区间内 p 的倍数（约 span/p 个），
    命中的才整除并记指数。区间内 (素数, 倍数) 对总共只有
    span * Σ_{p<=sqrt(hi)} 1/p ≈ 3e6 次迭代，纯 Python 就能压到 ~0.5 s。

    前提：primes 必须**完整**覆盖 isqrt(max(ns))。这样试除完的余数
    必为 1 或素数（任何 <= hi 的合数都有 <= sqrt(hi) 的素因子）。
    调用方必须自行保证这个前提，否则分解可能不完整。

    返回 list[dict]，与 factorint 语义一致。
    """
    m = len(ns)
    if m == 0:
        return []
    lo = min(ns)
    hi = max(ns)
    span = hi - lo + 1
    # ns 必须互不相同（同一块的 q 互不相同，q-1 也互不相同）
    pos = [-1] * span
    for i, n in enumerate(ns):
        pos[n - lo] = i
    rem = list(ns)
    out = [{} for _ in range(m)]
    need = math.isqrt(hi)
    for p in primes:
        if p > need:
            break
        first = (-lo) % p          # j 使 lo+j 是 p 的倍数
        for j in range(first, span, p):
            i = pos[j]
            if i < 0:
                continue
            r = rem[i]
            e = 0
            while r % p == 0:
                r //= p
                e += 1
            rem[i] = r
            out[i][p] = e
    # 余数必为 1 或素数（前提：primes 覆盖 isqrt(hi)）
    for i in range(m):
        r = rem[i]
        if r > 1:
            out[i][r] = 1
    return out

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


def ps_score(fac, FMAX2=8388607):
    """等价于 build_ps_fac(fac) 返回值里 len(rest) 的那一项（不可用时返回 None）。

    build_ps_fac 对每个候选 F 都要构造 rest 列表并排序，只为拿到一个长度；
    这里用 O(1) 的结构判断算出同一个长度：rest 的长度只取决于 F 的
    「不同素因子个数 d」以及「哪些素因子 > FMAX2」，与具体取值无关。
    不可用时返回 None（与 build_ps_fac 返回 None 的情形一一对应）。

    等价性已用 115140 个候选 + 2500 个素数逐条比对验证：
    ps_score(fac) == len(build_ps_fac(fac)[1])。
    放在本模块是为了让慢速版 make_cert 与快速版 p2m_gen_fast 共用同一份，
    避免两处逻辑漂移。
    """
    d = len(fac)
    big = 0
    big_e1 = False
    has_e1 = False
    for (p, e) in fac:
        if e == 1:
            has_e1 = True
        if p > FMAX2:
            big += 1
            big_e1 = (e == 1)
    if has_e1:
        # 有一个 e==1 的素数可以当 fr：rest = fac 去掉它，长度恒为 d-1。
        # 只要把「唯一可能超 FMAX2 的那个素数」选作 fr 就合法。
        if big == 0 or (big == 1 and big_e1):
            return d - 1
        return None
    # 全部 e>=2：fr 取 fac[0]，rest = [(p0,e0-1)] + fac[1:]，长度 d，
    # 且 fac 里每个素数都必须 <= FMAX2。
    if d <= NPS_LIMIT and big == 0:
        return d
    return None


_SCORE_KEY = itemgetter(0, 1)


def _make_cert_core(q, verify=True, fac=None):
    """证书生成核心：慢速版 make_cert 与快速版 p2m_gen_fast._make_cert 共用。

    与旧实现**逐字节等价**（同样的 dict、同样的见证 a、同样的候选排序），
    差别只在下面三处等价改写 + 一处提速：

    1) 【等价改写】Pocklington 校验从「每个候选 F 一堆 pow」改成
       「每个 (q, a, 素因子 p) 一次 pow，跨候选复用」。
       旧式：ya = pow(a,R,q)，判 gcd(pow(ya, F//p, q) + q - 1, q) != 1。
       因 R*F = n 且 p | F，有
           pow(ya, F//p, q) = pow(a, R*(F//p), q) = pow(a, n//p, q)  （严格相等），
       且 gcd(x + q - 1, q) = gcd(x - 1, q)，
       故新旧两种写法判定的素因子集合完全一致、结果逐位相同。
       候选 F 被校验的素因子集合恰是 fac 的全部素因子
       （fr 与 prodP 里的素因子合起来 = fac 的素因子集合），
       于是「候选 F 通过校验」<=>「fac 的素因子集合与坏集合不相交」。
       pow 次数：每候选 ~6 次 -> 每 (q,a,p) 一次（~5 次），且惰性计算。

    2) 【等价改写】候选 F 的校验顺序改为「先 verify 后其余约束」。
       所有约束是 conjunction，命中的是同一个候选，输出不变；
       但被 verify 判掉的候选可以整个跳过 build_ps_fac。

    3) 【提速】DFS 只维护 e>0 的素因子表，候选快照用 list.copy()
       代替带过滤条件的 list 推导式。

    fac：可传入预先算好的 q-1 分解（批量分解路径），省掉逐个 factorint。
    """
    n = q - 1
    if n <= 0:
        return None
    r_limit = R_LIMIT
    nps_limit = NPS_LIMIT
    e_limit = E_LIMIT
    ps_f_limit = PS_F_LIMIT
    f_limit = F_LIMIT
    witnesses = WITNESSES
    lo_F = n // r_limit + 1
    # F > R+1 = n/F+1 ⇒ F^2 - F - n > 0 ⇒ F > (1+sqrt(1+4n))/2
    fmin = (1 + math.isqrt(1 + 4 * n)) // 2 + 1
    if fmin > lo_F:
        lo_F = fmin
    if fac is None:
        try:
            fac = factorint(n)
        except Exception:
            return None
    if not fac:
        return None
    items = sorted(fac.items(), key=lambda kv: -kv[0])   # 素因子降序
    nitems = len(items)

    # 每个素因子的 (p, 幂表, 指数遍历区间) 预先打包好：
    # DFS 是全流程最热的函数（每块 ~200 万次调用），原来在每次调用里
    # 反复做 len(pw) + range(...) + items[idx][0] 三次索引/构造，
    # 预计算后每次调用只剩一次 plan[idx] 索引。
    plan = []
    for p, e in items:
        pw = [1] * (e + 1)
        for k in range(1, e + 1):
            pw[k] = pw[k - 1] * p
        plan.append((p, pw, range(e, -1, -1)))
    nplan = len(plan)

    cands = []           # 全部 F > lo_F 的因子组合（F <= n 自然封顶）
    cap = cands.append
    def dfs(idx, cur, used, nz):
        if cur > lo_F:
            # nz 只含 e>0 的项；copy() 比「带过滤的 list 推导式」快得多
            cap((cur, nz.copy()))
        if idx >= nplan or used >= nps_limit:
            return
        p, pw, fes = plan[idx]
        for fe in fes:
            v = cur * pw[fe]
            # v 一定是 n 的因子（cur 的素因子与 p 不交，fe <= e），故 v <= n
            # 恒成立 —— 老代码里的 "if v > n: continue" 是死分支，去掉。
            nu = used + (1 if fe else 0)
            if nu > nps_limit:
                continue
            if fe:
                nz.append((p, fe))
                dfs(idx + 1, v, nu, nz)
                nz.pop()
            else:
                dfs(idx + 1, v, nu, nz)
    dfs(0, 1, 0, [])

    # 对每个 F 算 rest 长度，全局取 (nps 最小, F 最小)。
    # 单 F 的 build_ps_fac 无法降对数（fr 换位不改变 distinct-prime 数），
    # 必须跨 F 选择。e.g. F=2*3^2*7*59*1097 有 5 个素因子，怎么拆都 4 对；
    # 换 F=2*3*2162263 就只有 2 对。
    scored = []
    for F, f2 in cands:
        s = ps_score(f2)
        if s is None:
            continue
        scored.append((s, F, f2))
    scored.sort(key=_SCORE_KEY)

    # 坏素因子缓存：wcache[a] = [pow(a,n,q)!=1, {p: 是否坏}]
    wcache = {}
    for nps, F, f2 in scored:
        y = None
        if verify:
            for a in witnesses:
                w = wcache.get(a)
                if w is None:
                    # 旧式「pow(ya,F,q) != 1 就跳过该见证」<=>「pow(a,n,q) != 1」
                    # （R*F = n，ya = a^R）。见证可用 <=> pow(a,n,q) == 1。
                    w = [pow(a, n, q) == 1, {}]
                    wcache[a] = w
                if not w[0]:
                    continue
                dd = w[1]
                bad = False
                for fp, _e in f2:
                    v = dd.get(fp)
                    if v is None:
                        v = (gcd(pow(a, n // fp, q) - 1, q) != 1)
                        dd[fp] = v
                    if v:
                        bad = True
                        break
                if not bad:
                    y = a
                    break
            if y is None:
                continue
        R = n // F
        if R < 1 or R > r_limit or n % F:
            continue
        built = build_ps_fac(f2)
        if built is None:
            continue
        fr, prodP = built
        P = 1
        for (fp, ep) in prodP:
            P *= fp ** ep
        if F % P or F // P != fr:
            continue
        if fr > f_limit:
            continue
        # fr 必须满足 Lean 侧 fOK(fr) —— 见 fr_ok() 的推导。
        # （2026-12-27 修：老口径要求 fr > 池上界，过严，见 fr_ok 注释。）
        if not fr_ok(fr, f_limit):
            continue
        bad = False
        for (fp, ep) in prodP:
            if fp > ps_f_limit or ep > e_limit:
                bad = True
                break
        if bad:
            continue
        return dict(R=R, ps=prodP, fr=fr, F=F, a=y if verify else 2)
    return None


def make_cert(q, verify=True, fac=None):
    """为素数 q 生成 (R, ps, fr)。成功返回 dict，失败返回 None。

    约束（Lean certOK/fOK/打包共同决定）：
      1 <= R <= R_LIMIT；F = n/R 整除；F > R+1（即 q<(F+1)^2）；
      fr = F/prodP <= F_LIMIT 且 fr 素（由构造保证）；
      ps 每个 f <= PS_F_LIMIT、e <= E_LIMIT、len(ps) <= NPS_LIMIT。
    F 无独立上界（fr<=F_LIMIT 由 fr 是 F 的真因子保证，F 可到 1e9*P）。
    DFS 枚举 F 的因子组合，升序取第一个全约束通过的。
    """
    return _make_cert_core(q, verify=verify, fac=fac)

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
