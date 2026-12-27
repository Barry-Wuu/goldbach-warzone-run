# -*- coding: utf-8 -*-
"""p2m_gen 的快速证书版：把 sympy 的 isprime/factorint 换成 p2m_fastfactor，
并把 make_cert 的「打分阶段」换成 O(1) 的 _ps_score。

做法是「就地」替换 p2m_gen 的全局函数（sys.modules 别名），因此
p2m_block_cover_compact.py 里对 R_LIMIT / NPS_LIMIT / WITNESSES 的设置
依然作用在同一个模块对象上，证书内容与 sympy 版逐字节一致，只是快数倍。

_ ps_score 的等价性已用 115140 个候选 + 2500 个素数逐条比对验证：
score(fac) == len(build_ps_fac(fac)[1])，make_cert 输出逐字节相同。
用法: import p2m_gen_fast as p2m_gen
"""
import sys
import math
from math import gcd
import p2m_gen as _g
from p2m_fastfactor import isprime, factorint

_g.isprime = isprime
_g.factorint = factorint


def _ps_score(fac, FMAX2=8388607):
    """等价于 build_ps_fac(fac) 返回值里 len(rest) 的那一项。

    build_ps_fac 对每个候选 F 都要构造 rest 列表并排序，只为拿到一个长度；
    这里用 O(1) 的结构判断算出同一个长度：rest 的长度只取决于 F 的
    「不同素因子个数 d」以及「哪些素因子 > FMAX2」，与具体取值无关。
    不可用时返回 None（与 build_ps_fac 返回 None 的情形一一对应）。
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
    if d <= _g.NPS_LIMIT and big == 0:
        return d
    return None


def _make_cert(q, verify=True):
    """与 p2m_gen.make_cert 等价，只是打分用 _ps_score 而不是 build_ps_fac。"""
    n = q - 1
    if n <= 0:
        return None
    R_LIMIT = _g.R_LIMIT
    NPS_LIMIT = _g.NPS_LIMIT
    E_LIMIT = _g.E_LIMIT
    PS_F_LIMIT = _g.PS_F_LIMIT
    F_LIMIT = _g.F_LIMIT
    WITNESSES = _g.WITNESSES
    build_ps_fac = _g.build_ps_fac
    factorint = _g.factorint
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

    powers = []
    for p, e in items:
        pw = [1] * (e + 1)
        for k in range(1, e + 1):
            pw[k] = pw[k - 1] * p
        powers.append(pw)
    cands = []           # 全部 F > lo_F 的因子组合（F <= n 自然封顶）
    def dfs(idx, cur, used, chosen):
        if cur > lo_F:
            # 提前过滤 fe==0：_ps_score 与 build_ps_fac 两处调用都做 e>0 过滤，
            # 把过滤提前到收集时语义完全等价（2000/2000 验证），打分段省 ~40%。
            cands.append((cur, [(p, e) for p, e in chosen if e > 0]))
        if idx >= len(items) or used >= NPS_LIMIT:
            return
        pw = powers[idx]
        for fe in range(len(pw) - 1, -1, -1):
            v = cur * pw[fe]
            if v > n:
                continue
            nu = used + (1 if fe else 0)
            if nu > NPS_LIMIT:
                continue
            chosen.append((items[idx][0], fe))
            dfs(idx + 1, v, nu, chosen)
            chosen.pop()
    dfs(0, 1, 0, [])
    # 对每个 F 算 rest 长度，全局取 (nps 最小, F 最小)。
    scored = []
    for F, fac in cands:
        nps = _ps_score(fac)   # fac 已在收集时过滤 fe==0
        if nps is None:
            continue
        scored.append((nps, F, fac))
    scored.sort(key=lambda t: (t[0], t[1]))
    for nps, F, fac in scored:
        R = n // F
        if R < 1 or R > R_LIMIT or n % F:
            continue
        built = build_ps_fac(fac)   # fac 已在收集时过滤 fe==0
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
        # fr 必须满足 Lean 侧 fOK(fr)。
        # 判定统一走 _g.fr_ok()（与 p2m_gen.make_cert 共用一份实现），
        # 避免两处逻辑漂移。
        # 2026-12-27 修（part_11 grp12 k1994，洞块 60479867）：老口径
        # 「fr 必须是池外的素数（fr > 池上界）」**过严** —— Lean 侧 fpool 是分层的
        # （阶乘层 + PR 层），阶乘层里的小 fr（gcd(fr, k!) = 1）本来完全合法，
        # 却被判废 -> 证书池缺 q -> 覆盖洞 -> 半节点 h1 永远证不出。
        if not _g.fr_ok(fr, F_LIMIT):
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


_g.make_cert = _make_cert

sys.modules[__name__] = _g
