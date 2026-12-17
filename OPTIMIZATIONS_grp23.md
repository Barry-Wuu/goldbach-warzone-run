# grp23 战区提速改造（2026-12-18）

在 grp17 版快分解/并行实现的基础上，把 grp23（blocks 52880000-52919999）剩余 link 的
CI pipeline 升级为「4 路并行块证书 + 快因子分解」，直接缩短每个 chunk job 的前置耗时。

## 复用的基础件（来自 grp17 改造，未改动）

| 文件 | 作用 |
|---|---|
| `p2m_fastfactor.py` | 纯 Python Miller-Rabin + Brent-Pollard rho，替代 sympy 的 `isprime/factorint` |
| `p2m_gen_fast.py` | 就地把 `p2m_gen` 的 `isprime/factorint` 换成快实现（同一命名空间） |
| `p2m_block_cover_fast.py` | `p2m_block_cover_compact.py` 的快分解版，产物逐字节相同 |

## grp23 的改动

`s52` 起（`s52..s80`）生成的 `p2m_chunk_pipeline_sNN.py` 中，stage 1 由

```
for B in range(B0, B0 + NB):
    ... p2m_block_cover_compact.py B ...
    ... p2m_pack_tight23.py B ...
```

替换为

```
def block_job(B):
    wp = p2m_block_<B>_walk23.json
    if 不存在: run('p2m_block_cover_fast.py', B)
    run('p2m_pack_tight23.py', B)      # 无论是否缓存都必须打包

with ThreadPoolExecutor(max_workers=4) as ex:
    for msg in ex.map(block_job, range(B0, B0 + NB)):
        log(msg)
```

其余阶段（emit 布局、提交、轮询、state、节点已 Proved 跳过）保持不变。
`max-parallel: 6` 也不变——平台侧同时消化的 Lean 验证约 5 个，调高只会让
`/verify` 排队变长并逼近 300s 验证超时。

## 实测数据（grp23 块段，本地 5 核沙箱）

单块（B=52903500，blocks 52899500-52900000 附近同量级）：

| 实现 | 耗时 | 产物 md5 (`p2m_block_52903500_walk23.json`) |
|---|---|---|
| `p2m_block_cover_compact.py`（sympy、串行） | 11.3 s | `ea826343ed39d56fbacaeb16c8742b98` |
| `p2m_block_cover_fast.py`（快分解） | 6.8 s | `ea826343ed39d56fbacaeb16c8742b98` |

整 chunk（20 块，B0=52905500）：

| 方案 | certs（20 块生成+打包） | 备注 |
|---|---|---|
| 串行 sympy（旧 s40/s47/s49/s50 pipeline） | ~226 s（按 11.3 s/块折算） | 单 job 约 5-6 min |
| **4 路并行 + 快分解（新 s52+ pipeline）** | **39.1 s** | emit 后 solution 1,040,829 B（1016.4 KB，< 1 MiB） |

块证书阶段约 **5.8×** 提速；整 job 墙钟仍以平台验证队列为主（约 9-15 min），
但 runner 占用更短、批次周转更快，并且省下的时间降低 4h job 超时的风险。

## 战法层面的节省（不改代码）

* 只给「还没 Proved 的 chunk」建节点：s40 只建 16 个（复用已 Proved 的 9 个），
  s47 只建 19 个（复用 6 个），s49/s50/s52-s80 各 25 个；pipeline 的 stage 0
  会自动跳过已 Proved 的节点，重复 dispatch 也不会白跑。
* 一个 link 跑完（25 个 chunk 全 ACCEPTED）再 dispatch 下一个 link 的 workflow，
  保持平台验证队列不堆积。
* 先提交 sketch（`SKETCH_ACCEPTED` 即登记 25 个 chunk 的 decomposition），
  再跑 CI；两者互不阻塞，节点齐了马上点亮 link，不必等全部 chunk 证完才补 sketch。
