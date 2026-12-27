# -*- coding: utf-8 -*-
"""p2m_gen 的快速证书版：把 sympy 的 isprime/factorint 换成 p2m_fastfactor。

做法是「就地」替换 p2m_gen 的全局函数（sys.modules 别名），因此
p2m_block_cover_compact.py 里对 R_LIMIT / NPS_LIMIT / WITNESSES 的设置
依然作用在同一个模块对象上，证书内容与 sympy 版逐字节一致，只是快数倍。

make_cert 的实现本体放在 p2m_gen._make_cert_core —— 慢速版与快速版**共用
同一份实现**，避免两处逻辑漂移（2026-12-28 从 p2m_gen_fast 迁过来）。
本模块只负责两件事：
  1) 把 p2m_gen.factorint / isprime 换成 p2m_fastfactor 的纯 Python 实现；
  2) 把 p2m_gen.make_cert 换成支持 fac=（预分解）入参的包装。

用法: import p2m_gen_fast as p2m_gen
"""
import sys
import p2m_gen as _g
from p2m_fastfactor import isprime, factorint

_g.isprime = isprime
_g.factorint = factorint

# 兼容旧引用：ps_score 现在住在 p2m_gen（两版共用）
_ps_score = _g.ps_score


def _make_cert(q, verify=True, fac=None):
    """与 p2m_gen.make_cert 等价（共用 _make_cert_core）。

    fac：可传入预先算好的 q-1 分解（批量分解路径），省掉逐个 factorint。
    """
    return _g._make_cert_core(q, verify=verify, fac=fac)


_g.make_cert = _make_cert

sys.modules[__name__] = _g
