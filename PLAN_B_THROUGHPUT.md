# 方案 B（准备段并行）最终吞吐结论

实测日期：2026-12-26（part_11 战区：grp09 / grp10 满编战区 + grp08 收尾战区）
测量口径：GitHub Actions run/job 时间戳（created_at / started_at / completed_at）
＋ 平台 `/theorems/<tid>/decompositions` 的 chunk 节点 status 统计
＋ sweep 作业日志内嵌时间戳。

## 0. 一句话结论

方案 B **有效，但已不是当前瓶颈**：它把每轮准备段从 ~170 s 压到 **35–38 s**（−79%），
并彻底移出关键路径；但满编战区的轮距由 **chunk 阶段**（698 s/轮）决定，
方案 B 在满编战区只贡献 **~2.4 min/轮（≈16%）**。真正的硬顶是
**GitHub 托管 runner 的 20 并发上限**（实测并发峰值恰好 = 20）。

## 1. 准备段：方案 A vs 方案 B（同一战区 grp10，直接对照）

| 轮次 | run | 准备段路径 | sweep job 全程 |
|---|---|---|---|
| bootstrap 轮 | 51973789005 (16:15Z) | 完整准备段：ids 扫描 → **区块索引重扫 2000 区间（74 s）** → sketch 吸收/投递 8 link（79 s）→ plan refreshed / block guard | **~170 s** |
| 第 2 轮 | 51975212522 (16:26Z) | 方案 B 快路径 | 37 s |
| 第 3 轮 | 51976339378 (16:36Z) | 方案 B 快路径 | 35 s |
| 第 4 轮 | 51977939973 (16:49Z) | 方案 B 快路径 | **38 s** |
| 第 5 轮 | 51979547774 (17:02Z) | 方案 B 快路径 | 37 s |

方案 B 快路径内部构成（第 4 轮，job 160710332485）：

| 阶段 | 耗时 |
|---|---|
| ids 载入 +「按配置跳过区块索引刷新（本战区无并行节点）」 | +0 s |
| tree cross-check（2000 chunk 状态，用时 1 s） | +1 s |
| sketch 吸收 8 个 link | +9…+21 s |
| 状态表写出 2000 条 | +21 s |
| **fastprep：预取矩阵 69 项 → 复核平台状态** | +21 → +24 s |
| autosplit 扫出洞 chunk | +33 s |
| parent 归约检查 | +35 s |

省下的 ~133 s/轮 = 区块索引全量重扫（74 s）＋ plan/区间索引载入 ＋ dispatch 准备。

## 2. chunk 阶段：当前的真正瓶颈

| 指标 | 实测值 | 来源 |
|---|---|---|
| 每轮派发 chunk 数 | 98（预取矩阵 101 / 69 / 93 项，dispatch cap 96） | run 51976339378 jobs |
| 单 chunk 端到端 | **中位 110 s**（min 87 / max 170） | job started_at → completed_at |
| 其中证书阶段 | 54 s（certs done in 54s, fok=15425888400） | chunk 日志 |
| 产物 | p2m_tpl_ext6.lean inline，875,199 字符 / 854.7 KB | chunk 日志 |
| **runner 并发峰值** | **20**（＝ workflow 的 max-parallel: 20） | 98 个 job 时间戳统计 |
| chunk 阶段墙钟 | 16:45:10 → 16:56:48 = **698 s** | run 51976339378 |

即：98 个 chunk ÷ 20 并发 = 5 波 × ~110 s ≈ 550–700 s。
GitHub 托管 runner 在免费档的**账号级并发上限就是 20**，实测并发峰值恰好顶到 20 →
98 个 chunk 排队等待，**再调大 max-parallel 不会提高吞吐，只会让队列更长**。

## 3. 轮距由 concurrency 串行决定

sweep 工作流带 `concurrency: group: sweep-grp10-p11, cancel-in-progress: false`，
下一轮必须等上一轮 run 整体结束。实测：

| 上一轮最后一个 job 结束 | 下一轮 sweep 启动 | 间隔 |
|---|---|---|
| 16:56:48 | 16:57:05 | 17 s |
| 17:06:53 | 17:06:59 | 6 s |

grp10 实测轮距：700 / 556 / 803 / 803 s（均 ~750 s ≈ 12.5 min）。
grp09 实测轮距：503–1003 s（均 ~750 s）。

**轮距 ≈ 准备段 + chunk 阶段**：满编时 698 + 37 ≈ 735 s，与实测 ~750 s 吻合。

## 4. 轮距与派发量的关系（grp08 收尾战区，同一工作流）

| 轮次 | 派发 chunk 数 | 单 chunk 中位 | run 全长 | 轮距 |
|---|---|---|---|---|
| 10:04:10 | 98 | 112 s | 1230 s | — |
| 10:27:53 | 16 | 112 s | 531 s | 443 s |
| 10:35:16 | **0** | — | 245 s | 241 s |
| 10:39:17 | **0** | — | 158 s | 154 s |
| 10:41:51 | **0** | — | 169 s | 154 s |
| 10:44:35 | **0** | — | 167 s | 164 s |
| 10:47:19 | **0** | — | 202 s | 164 s |

注意：grp08 收尾期的短轮距**不是**方案 B 的功劳，而是**已经没有 chunk 可派**
（chunks=0，只剩 link / 父归约收尾）。方案 B 在这里的作用是把每轮固定开销里的
准备段从 ~170 s 压到 ~37 s，使「无活轮」里 prep 的占比从 ~74% 降到 ~15%。

## 5. 实测吞吐与推算

grp10：16:15Z bootstrap → 17:12Z，已证 **455 / 2000** chunk，57 min → **8.0 chunk/min**
（≈160 块/min，每 chunk 20 块）。单轮计数：189@16:44 → 241@16:49 → 424@17:02 → 455@17:12。

grp09 同口径：12:04Z bootstrap → 16:03Z 收官，2000 chunk / 4.0 h ≈ **8.3 chunk/min**。

- grp10 剩余 1545 chunk ≈ **3.2 h** 收完。
- part_11 剩余 grp10…grp25 共 16 组 × 2000 chunk = 32,000 chunk，按 8.3 chunk/min
  ≈ **64 h ≈ 2.7 天**（此为 GitHub 托管舰队的口径；Kaggle 舰队另计 7 分片 × 4 worker = 28 kernel）。

## 6. 方案 B 的净收益（按战区形态）

| 战区形态 | 轮距构成 | 方案 B 贡献 | 相对收益 |
|---|---|---|---|
| 满编（98 chunk/轮） | chunk 阶段 698 s（93%）+ prep 37 s | 少走 133 s/轮 | **~16%** |
| 收尾（16 chunk/轮） | chunk 阶段 ~110 s + prep | 少走 133 s/轮 | ~40% |
| 无活（0 chunk/轮） | 固定开销 ~160 s + prep | 少走 133 s/轮 | **~83%** |

**判定**：方案 B 该做且已做、确实把准备段从关键路径上摘掉了；但在满编战区它不是瓶颈，
继续加码方案 B（比如再省 10 s）不会有任何吞吐变化。

## 7. 下一步提速的杠杆（按性价比排序）

1. **并发宽度**：GitHub 托管 runner 免费档硬顶 20 并发，已顶满 → 只能走外置算力。
   现成的是 Kaggle 舰队（grp10：7 分片 × 4 worker = 28 kernel，3 个账号 caps 5/1/1）。
   它的分片怎么切区间、每 kernel 实际产出多少 chunk，需要单独测。
2. **单 chunk 成本**：110 s 中证书阶段占 54 s。证书阶段已 4 路并行
   （p2m_chunk_pipeline_fast.py），再加并行只能吃到核数上限。
3. **不要动 max-parallel**：超过 20 只会让 GitHub 排队，不增加吞吐。

## 8. 已知自愈异常（记录，不修）

bootstrap-part11 于 2026-12-26T10:49Z 失败：8 个 link 并发创建全部报「提交失败」，
脚本空转 14.5 min 后退出 1。

- 实际 link 节点**已被平台接受**：12:04Z 重跑时 8 个 link 全部 found 回领，
  DONE links=8/8 open=8 failed=[] → 这是**回执解析的假阴性**，不是建链失败。
- 自愈成立：p2m_bootstrap_links_conc.py 先吸收同区间已有节点、缺口才新建，逻辑幂等，
  重复建链不可能发生。
- 代价：1 次失败 run ＋ 约 1 h 战区空转（10:50 → 12:04）。可接受，不修。
  若要修，方向是让 worker 在「提交超时但节点可能已建」时回查确认，而不是直接判失败。

## 9. 复现方式

    # 轮距表
    python3 /workspace/.work/scratch/gh_round_table.py
    # chunk 时长与并发峰值
    python3 /workspace/.work/scratch/chunk_dur.py
    # 准备段逐阶段耗时（方案 A/B 对照）
    python3 /workspace/.work/scratch/cmp_rounds.py
    # 平台侧 chunk 进度（按 link 统计 Proved）
    python3 /workspace/.work/scratch/chunk_stats.py <parent_tid>
