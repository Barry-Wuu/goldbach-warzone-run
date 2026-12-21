#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2 打包入口（blockOK 复用式 + 索引式分派）。

ext2 = 窄池档（PR 池 36742#、fOK 1350048048）。
默认 import 共享定义 RSFrame_lib（最宽档，阶梯是各档位的超集）——各档位共用
同一个打包器 + 同一套 15-bit seg 编码，块数据与档位无关，所以 import 之后
**各档位的证明体逐字节相同**（实测 md5 一致）。想回退内联：
P2M_IMPORT_FRAMEWORK=inline。

实现统一在 emit_cover20_tight_idx.py：
  * 块数据收进 DS / PEOFFS / MES / FUELS 四个列表，块检查 blkOK i；
  * 策略（inv_init -> seg_sound -> fin_sound）只写一份：blockOK_cov；
  * cov 用算术块号 i = (n - LO) / 10^6 一次定位 + interval_cases 选块，
    不再写 20 路 by_cases 分派（平台实测 ACCEPTED）。

用法: python emit_cover20_tight_ext2.py <B0>    （P2M_NB 由 plan 传）
"""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault('P2M_TPL', 'p2m_tpl_ext2.lean')
os.environ.setdefault('P2M_IMPORT_FRAMEWORK', 'RSFrame_lib')
runpy.run_path(os.path.join(HERE, 'emit_cover20_tight_idx.py'), run_name='__main__')
