#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext5 打包入口（blockOK 复用式 + 索引式分派）。

ext5 = 更宽池（PR 池 114031#、fOK 13003297023），救 grp05 的两个洞。
布局与 ext4 完全一致，只换模板。

实现统一在 emit_cover20_tight_idx.py：
  * 块数据收进 DS / PEOFFS / MES / FUELS 四个列表，块检查 blkOK i；
  * 策略（inv_init -> seg_sound -> fin_sound）只写一份：blockOK_cov；
  * cov 用算术块号 i = (n - LO) / 10^6 一次定位 + interval_cases 选块，
    不再写 20 路 by_cases 分派（平台实测 ACCEPTED）。

用法: python emit_cover20_tight_ext5.py <B0>    （P2M_NB 由 plan 传）
"""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('P2M_TPL', 'p2m_tpl_ext5.lean')
runpy.run_path(os.path.join(HERE, 'emit_cover20_tight_idx.py'), run_name='__main__')
