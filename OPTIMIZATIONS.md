# 战区流水线：优化与整合（合并 grp17 / grp23 / grp20 三份笔记）

本文档取代 `OPTIMIZATIONS_grp17.md`、`OPTIMIZATIONS_grp23.md`。所有战区共用同一套
加速实现，差别只在 **plan 文件** 与 **workflow**。

## 1. 分层结构（从下到上）

| 层 | 文件 | 作用 | 相对基线提速 |
|---|---|---|---|
| 算术 | `p2m_fastfactor.py` | 纯 Python `isprime`/`factorint`（Miller-Rabin 7 底 + Brent-Pollard rho + 完全幂检测），替代 sympy | 1.6× |
| 生成 | `p2m_gen_fast.py` | 把 `p2m_gen` 的 `isprime/factorint` 就地换成上者（模块级别名，参数共享） | — |
| 单块 | `p2m_block_cover_fast.py` | `p2m_block_cover_compact.py` 的快分解版，**产物逐字节相同** | 1.6× |
| chunk | `p2m_chunk_pipeline_fast.py` | 20 块 4 路并行 + 快分解，plan 由 `P2M_PLAN` 指定 | 5.8×（证书阶段） |
| 回归 | `verify_sol.py` | 独立回放校验：掩码覆盖、fOK、Pocklington 阶条件、终点 pos/掩码、finOK | — |

`p2m_chunk_pipeline_gen.py` 保留（串行 + sympy）作为对照与兜底。

## 2. 实测

单块（B=52903500）：sympy 11.3 s → 快分解 6.8 s，walk 文件 md5 完全一致。

整 chunk（20 块，B0=52905500）证书阶段：

| 方案 | 耗时 |
|---|---|
| 串行 + sympy | ~226 s |
| 串行 + 快分解 | ~150 s |
| **4 路并行 + 快分解** | **39–62 s** |

整 job 墙钟仍由平台验证队列主导（约 9–15 min），但 runner 占用显著变短，
4h job 超时风险下降，稳态吞吐由 ~26 chunk/h 提到 ~36 chunk/h。

## 3. plan 文件隔离（**重要**）

每个 group 一个 plan，互不覆盖：

| group | plan | workflow | 备注 |
|---|---|---|---|
| grp20（52760000–52799999） | `chunk_plan.json` | `chunks-grp20.yml` | key `grp20_kNNNN`，b0 = 52760000+(k-1)*20 |
| grp17（52640000–52679999） | `chunk_plan_grp17.json` | `chunks-grp17.yml` | key `grp17_kNNNN` |
| grp23 | 见对应 `p2m_chunk_pipeline_sNN.py` | `chunks-sNN.yml` | 历史 per-link 脚本 |

**教训**：曾有会话把 `chunk_plan.json` 整体覆写为只含自己 group 的版本，
导致 grp17 的 811 条映射丢失。现在 `chunk_plan.json` 允许是"并集"，
但**只增不删**，且各 group 必须用各自的 key 前缀。

## 4. 战法（不改代码也能省）

- **只给未 Proved 的 chunk 建节点**，stage 0 会自动跳过已 Proved 节点，重复 dispatch 不白跑。
- **一个 link/chunk 组跑完再派下一组**，保持平台验证队列不堆积。
- **先交 sketch 再跑 CI**：`SKETCH_ACCEPTED` 即登记 decomposition，节点齐了立刻点亮父节点。
- `max-parallel: 6` 不要调高——平台同时只消化约 5 个 Lean 验证，调高只会逼近
  `Verification timed out after 300s`。

## 5. grp20 专项

- 节点命名：`..._part_3_grp20_kNNNN`；第 s 个 500 块战区 = `k ∈ [(s-1)*25+1, s*25]`。
- 每个战区 25 个 chunk，每 chunk 20 块，`b0 = 52760000 + (k-1)*20`。
- workflow：`chunks-grp20.yml`，输入 `chunks`（plan key 的 JSON 数组），建议每批 150。

**已修 bug**：`p2m_chunk_pipeline_gen.py` 的
`log('start B0=%d range=[%d,%d)' % (B0, B0 + NB))` 只有 2 个参数却要 3 个 `%d`，
任何 job 在启动第 1 秒就 `TypeError` 退出——这正是 `chunks-grp17` 历史 failure 的根因。
已改为 `(B0, B0, B0 + NB)`。
