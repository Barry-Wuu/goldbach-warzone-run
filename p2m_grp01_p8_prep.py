#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp01 part_8 prep wrapper: 复用参数化的 p2m_grp05_prep, 供 auto_split 拆块用。

auto_split 只用到本模块的 PREFIX/BASE/CHUNK/NCHUNK/theorem_body/
natural_language/PREAMBLE/SOURCE/TAGS/short 这些符号，全部由 grp05_prep
按环境变量参数化提供。这里设置 grp01 参数后加载它。
"""
import os, sys, importlib.util

WD = os.path.dirname(os.path.abspath(__file__))
# grp01 part_8 参数（20 link × 100 chunk × 20 块）
os.environ['P2M_GRP'] = 'grp01'
os.environ['P2M_PART'] = 'part_8'
os.environ['P2M_GRPBASE'] = '57000000'
os.environ['P2M_PARENT_TID'] = 'bff19d8a-0cf0-5652-a883-7ce5d97812a0'
os.environ['P2M_NLINK'] = '20'
os.environ['P2M_NCHUNK'] = '100'
os.environ['P2M_LINK_BLOCKS'] = '2000'
os.environ['P2M_CHUNK'] = '20'
os.environ['P2M_TAG'] = 'p8'

spec = importlib.util.spec_from_file_location('grp05_prep', os.path.join(WD, 'p2m_grp05_prep.py'))
_m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_m)

# 把 grp05_prep 的符号导出为本模块符号
PREFIX = _m.PREFIX
BASE = _m.BASE
CHUNK = _m.CHUNK
NCHUNK = _m.NCHUNK
NLINK = _m.NLINK
LINK_BLOCKS = _m.LINK_BLOCKS
PARENT_TID = _m.PARENT_TID
PREAMBLE = _m.PREAMBLE
SOURCE = _m.SOURCE
TAGS = _m.TAGS
short = _m.short
theorem_body = _m.theorem_body
natural_language = _m.natural_language

if __name__ == '__main__':
    print('grp01 prep wrapper: PREFIX=%s BASE=%s CHUNK=%s NCHUNK=%s' % (PREFIX, BASE, CHUNK, NCHUNK))
