# -*- coding: utf-8 -*-
"""模板 -> Lean 侧 fOK 参数表。

verify_sol.py 会从 solution 源码里自动探测 fOK 上限 / 素数池上界 / PR 层起点，
但**定义导入**（框架不内联）的 solution 里没有这些字面量，探测不到，
必须由调用方按模板显式传参，否则本地回放会按 ext2 的窄口径判 fr 不合法。

各模板的口径（与 p2m_mk_tpl_ext*.py 生成的一致）：

    模板            fOK 上限        素数池上界   PR 层起点(=PR_TIER)
    ext2            1350048048      36742        36864
    ext3            1773504768      42112        42436
    ext4            5988283455      77383        77841
    ext5            13003297023     114031       114244
    ext6            15425888400    124200       124609
"""
import os

TEMPLATES = {
    'emit_cover20_tight_ext2.py': ('1350048048', 36742, 36864),
    'emit_cover20_tight_ext3.py': ('1773504768', 42112, 42436),
    'emit_cover20_tight_ext4.py': ('5988283455', 77383, 77841),
    'emit_cover20_tight_ext5.py': ('13003297023', 114031, 114244),
    'emit_cover20_tight_ext6.py': ('15425888400', 124200, 124609),
}
DEFAULT = TEMPLATES['emit_cover20_tight_ext2.py']


def params(emit):
    """返回 (fok, pool_max, pr_tier)；未知模板退回 ext2 口径。"""
    return TEMPLATES.get(os.path.basename(emit or ''), DEFAULT)
