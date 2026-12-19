#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext5 打包入口：布局与 ext4 完全一致，只把模板换成 p2m_tpl_ext5.lean。

ext5 = 素数池 114031#、fOK 上限 13003297023（114032^2-1），
专门救 20 块 -> 10 块 + ext4 仍然出洞的两个 chunk：
  grp05_k0014b_h1（洞 213778 @ block 52160261，需要 fr >= 1.198e10）
  grp05_k0592b_h1（洞  59021 @ block 52171821，需要 fr >= 1.138e10）

用法: python emit_cover20_tight_ext5.py <B0>   （P2M_NB 由 plan 传 10）
"""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ['P2M_TPL'] = 'p2m_tpl_ext5.lean'
runpy.run_path(os.path.join(HERE, 'emit_cover20_tight_ext4.py'), run_name='__main__')
