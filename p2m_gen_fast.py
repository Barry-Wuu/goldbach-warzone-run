# -*- coding: utf-8 -*-
"""p2m_gen 的快速证书版：把 sympy 的 isprime/factorint 换成 p2m_fastfactor。

做法是「就地」替换 p2m_gen 的两个全局函数（sys.modules 别名），因此
p2m_block_cover_compact.py 里对 R_LIMIT / NPS_LIMIT / WITNESSES 的设置
依然作用在同一个模块对象上，证书内容与 sympy 版逐字节一致，只是快数倍。
用法: import p2m_gen_fast as p2m_gen
"""
import sys
import p2m_gen as _g
from p2m_fastfactor import isprime, factorint

_g.isprime = isprime
_g.factorint = factorint

sys.modules[__name__] = _g
