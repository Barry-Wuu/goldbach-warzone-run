# -*- coding: utf-8 -*-
"""批量生成块证书：同一进程内跑多个块，共享 base_primes 缓存（省 ~1.5s/块）。

用法: python3 gen_batch.py <B1> <B2> ...
已存在 p2m_block_<B>_packed.json 的块会跳过。
"""
import os, sys, subprocess

WD = '/workspace/warzone_ci'
sys.path.insert(0, WD)
os.environ.setdefault('P2M_BASE_BOUND', '7400000')

import p2m_gen
from functools import lru_cache

_cached = lru_cache(maxsize=8)(p2m_gen.base_primes)
p2m_gen.base_primes = _cached
import p2m_block_cover_fast as cov
cov.base_primes = _cached

for arg in sys.argv[1:]:
    B = int(arg)
    if os.path.exists(os.path.join(WD, 'p2m_block_%d_packed.json' % B)):
        continue
    sys.argv = ['gen_batch', str(B)]
    cov.main()
    subprocess.run([sys.executable, 'p2m_pack_tight23.py', str(B)], cwd=WD,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('DONE', B, flush=True)
