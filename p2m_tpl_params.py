# -*- coding: utf-8 -*-
"""模板/框架 -> Lean 侧 fOK 参数表。

平台侧现在只有**一份**共享框架定义 RSFrame_lib（素数池 124200#、fOK 15425888400，
层级 2!/8!/80!/177!/205!/278!/337!/352! 然后 PR）。证明体默认 import 它，
所以任何模板生成的证书，验算时都应该按 RSFrame_lib 的口径判定。

verify_sol.py 会从 solution 源码里自动探测 fOK 上限 / 素数池上界 / PR 层起点，
但**定义导入**的 solution 里没有这些字面量，探测不到，必须由调用方显式传参。

    canonical : 证明体 import Definitions.Def_RSFrame_lib（默认路径）
    inline    : 证明体内联模板的框架（P2M_IMPORT_FRAMEWORK=inline），
                这时才用下面 TEMPLATES 里的模板口径

    RSFrame_lib      15425888400   124200   124609
    ext2             1350048048     36742    36864
    ext3             1773504768     42112    42436
    ext4             5988283455     77383    77841
    ext5             13003297023   114031   114244
    ext6             15425888400   124200   124609
    ext7             24869920803   157701   158404
"""
import os

CANONICAL = ('15425888400', 124200, 124609)

TEMPLATES = {
    'emit_cover20_tight_ext2.py': ('1350048048', 36742, 36864),
    'emit_cover20_tight_ext3.py': ('1773504768', 42112, 42436),
    'emit_cover20_tight_ext4.py': ('5988283455', 77383, 77841),
    'emit_cover20_tight_ext5.py': ('13003297023', 114031, 114244),
    'emit_cover20_tight_ext6.py': ('15425888400', 124200, 124609),
    'emit_cover20_tight_ext7.py': ('24869920803', 157701, 158404),
}
DEFAULT = TEMPLATES['emit_cover20_tight_ext2.py']


def params(emit, inline=False):
    """返回 (fok, pool_max, pr_tier)。

    inline=False（默认）：证明体 import 共享定义 RSFrame_lib，按规范口径判定。
    inline=True：证明体内联模板框架，按模板自己的口径判定。
    """
    if not inline:
        return CANONICAL
    return TEMPLATES.get(os.path.basename(emit or ''), DEFAULT)
