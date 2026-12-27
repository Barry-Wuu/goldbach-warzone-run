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

## 10. 追加：chunk 作业时间结构与已实施的提速（2026-12-27）

补测了 chunk 作业的完整时间轴（GitHub runner，20 块/chunk）：

| 段 | 耗时 |
|---|---|
| setup（clone + setup-python + pip install numpy） | 10.7 s |
| 证书阶段（20 块 ÷ 4 worker × ~11 s） | 54.8 s |
| emit + submit（产物 875,223 B inline，ext6 模板） | 2 s |
| **提交后 NOWAIT 空等** | **30.8 s** |
| artifact 上传 + runner 收尾 | ~12 s |
| **合计** | **110 s** |

平台侧核验延迟（accepted_at − created_at）中位 **208 s**（区间 145–314 s）。
这意味着 `P2M_WAIT_SEC=30` 的等待窗口**根本抓不到编译期失败**（失败要 145 s+ 才成形），
30.8 s 纯属占着 runner 槽位空转。

### 已实施（commit `f75d1f7`）

1. 125 个 `sweep-grp*-p11..p15.yml` 的 chunk job env：`P2M_WAIT_SEC: '30'` → `'0'`
   （仓里本就有 3 个 workflow 用 0）。
2. `p2m_chunk_pipeline_fast.py`：**终态判定挪到 NOWAIT 超时判定之前**。
   否则 WAIT_SEC=0 时 NOWAIT 几乎立刻成立，会把平台当场的 ACCEPTED/FAILED
   覆写成 SUBMITTED，把「秒回的硬错误」洗掉。

预期：chunk 作业 110 s → ~80 s，runner 侧容量 10.9 → 15 chunk/min。
**回退方式**：若平台侧才是天花板、核验延迟超过认领 TTL（`P2M_CLAIM_TTL=1800` s）
导致重复派工，把 WAIT_SEC 调回 30 即可（一条 sed + push）。

### 查过但没动的

- **`max-parallel`**：跨全部 workflow 统计，账号级并发**恒定 19–20**（免费档硬顶），
  调大只会让 job 排队，不增吞吐。
- **证书阶段**：4 worker 跑在 4 vCPU 上已打满，再快只能动数学本身。
- **换 import 模式（RSFrame_lib）**：框架只占 ~65 KB，875 KB → 810 KB，省 7%，不值当。
- **平台积压**：抽样 `PENDING` = 0 → 当时是我们 runner 侧受限，不是平台。

### 附带查明

`p2m_rechain.py` 里的 `dispatch('kaggle-p8-guard.yml', {})` 是**死代码**（该 workflow 文件不存在，
404，无副作用）。**真正的 guard 跑在 prep_next job 里**（`p2m_kaggle_guard.py`），它查 7 个分片的
kernel 状态并自动补齐死核（实测 2 个 ERROR → 补拉起 7 分片 28 核）。不影响运行，不修。


## 11. 追加：平台侧才是真墙（2026-12-27 晚，实测）

### 11.1 提速的真实效果

grp11 首个满编轮（21:13Z，96 块）实测：

| 指标 | 改前（grp10，28 轮） | 改后（grp11，5 轮） |
|---|---|---|
| chunk 作业中位 | 109–120 s | **74–89 s**（首个 80 s） |
| 96 块的 chunk 阶段 | 653–732 s | **504 s** |
| 作业失败 | 0 | **0** |

chunk 阶段呈波次量化：阶段 ≈ 波数 × 单作业时长 + 固定开销（98 块→5 波→~700 s；
46 块→3 波→~370 s；6 块→1 波→~139 s）。

### 11.2 但端到端速率没动：瓶颈在平台

| 战区 | 证实速率 |
|---|---|
| grp10（前 1 小时峰值） | 8.2 chunk/min |
| grp10（后 3.8 h 均值） | 6.35 chunk/min |
| grp11（首 42 min） | 4.24 chunk/min |
| grp11（近 37 min 均值） | 5.8 chunk/min |
| grp11（近 7 min） | 7.0 chunk/min |

**没有回退，但也没有突破** —— 因为限制在平台侧。

### 11.3 平台自身劣化（不是我们造成的）

按提交时刻统计核验延迟（accepted_at − created_at）：

| 提交时刻（UTC） | 样本 | 延迟中位 | p90 | max |
|---|---|---|---|---|
| 16:00 | 15 | 196 s | 291 s | 294 s |
| 16:30 | 51 | 385 s | 782 s | 951 s |
| 17:00 | 38 | **160 s** | 170 s | 179 s |
| 17:30 | 65 | **163 s** | 203 s | 301 s |
| 18:00 | 38 | 353 s | 629 s | 801 s |
| 18:30 | 29 | 529 s | 654 s | 663 s |
| 19:00 | 33 | 490 s | 633 s | 653 s |
| 19:30 | 27 | 529 s | 613 s | 656 s |
| 20:00 | 23 | 502 s | 600 s | 666 s |
| 21:00 | 9 | 446 s | 554 s | 554 s |
| 21:30 | 38 | 563 s | 656 s | 1108 s |

18:00Z 前后出现台阶（160 s → 500 s），而**我们的提交速率全程没变**（每轮 98 块、
110 s 作业、~10.9/min）→ 平台侧被别的负载压住了，不是我们。
旁证：账号全局 PENDING（`/submissions` 全局口径）始终 ≈ 我们自己战区的在飞数
（71 vs 71），说明 **Kaggle 内核并没有在往平台灌提交**（它们在跑但不产出）。

### 11.4 平台慢了之后的损失：26–50% 的提交被平台拒收

失败分类（grp11 抽样 16 条失败）：

| 占比 | 平台报错 |
|---|---|
| 44% | `Failed to compile solution module: Module compilation timed out after 300s` |
| 38% | `Submission rejected by the soundness guard: could not lex the submitted ...` |
| 19% | `Verification timed out after 300s` |

三类全是「模块太大 / 平台太慢」型。**这类失败不是我们逻辑错**，是纯浪费：
一次 chunk 作业 80 s 的证书计算 + 一次 300 s 的平台编译全打水漂，
失败块由 `release_failed_claims` 立刻释放认领，下一轮重派。

### 11.5 还能不能再省字节？——已经到头了

855–876 KB 的模块构成：

| 部分 | 字节 | 能否共享 |
|---|---|---|
| RSFrame 框架段（含 44,657 字符的 PR hex 字面量） | 71,559 | **已经共享**（平台定义 `Def_RSFrame_lib`） |
| 每块独享的证明数据（20 块 × ~44 KB） | ~805,000 | **不能**（每块数据都不同） |

已核实：CI 产物首行就是 `import Definitions.Def_RSFrame_lib`（ext8 同形，见本地 809 KB 产物首行
`import Definitions.Def_RSFrame_ext8`），框架段**早就在共享定义里**，`import Definitions.Def_RSFrame_ext8`），框架段**早就在共享定义里**，
ext6 的 emit 走 import 分支（`emit_cover20_tight_idx.py`：`IMPORT_FW` 默认 `RSFrame_lib`）。
所以 import 这条路**已经走到头**：最多只能再省 8.4%（框架段），而那 8.4% 已经在省了。

### 11.6 查过但**故意没动**的两处

**在飞上限（`p2m_dispatch.py --cap 96`）**：看着像能提吞吐（把并发压到编译不再超 300 s），
但实测口径不成立 ——

- 轮距 7–8 min，流水线必须有足够深度才能喂饱 20 并发 runner；
- 吞吐 = 在飞数 / 延迟，压低在飞数会**同比例**降吞吐（除非延迟降得更快）；
- 而延迟是平台侧外部负载决定的（见 11.3），压低我方并发**不会**让延迟下来。

→ 动它大概率净亏，不动。

**10 块/chunk（模块减半 → 编译时间减半 → 300 s 超时基本消失）**：
**整组**改法（平台的 link 分解从「8 link × 250 chunk × 20 块」改成
「8 link × 500 chunk × 10 块」）等于**重建 chunk plan**，与红线冲突 → 不做。

但用户 2026-12-27 给了更窄的授权：**只拆真正卡在 300 s 编译超时上的 chunk**
（一次性通过、未超时的 20 块节点保持原样）。这条用**按 chunk 的局部替换**
实现，不重建 plan —— 见第 12 节。

### 11.7 结论

1. runner 侧的浪费已经清掉（chunk 作业 −28%，5 轮 0 失败），这部分收益会在平台负载恢复时兑现。
2. 当前的端到端速率由**平台核验容量**决定，且平台自身在 18:00Z 后劣化了约 3 倍。
3. 我们能吃下的损失已经吃下；剩下 26–50% 的拒收是平台侧容量问题，不是流水线问题。
4. 真正剩下的杠杆是**每块证明数据的大小**（44 KB/块）—— 属于数据编码工程，
   不是配置改动，需要单独立项；本轮不做。

## 12. 追加：按 chunk 自适应拆分（2026-12-27 用户授权）

### 12.1 触发口径：只拆「正卡在编译超时上」的 chunk

| 平台提交流里该 chunk 的记录 | 动作 |
|---|---|
| 窗口内出现过 `Module compilation timed out after 300s`，且**当前没有在飞**、节点仍 Open | **拆**：建两个 10 块半节点并登记 |
| 最新一条是 PENDING（重试在飞） | 不动，等它的裁决 |
| 最新一条是 ACCEPTED（节点已 Proved） | 不拆 |
| 失败但不是编译超时（guard 词法失败 / 验证超时） | 不拆（病因不同，拆了没用） |

「撞过超时」+「当前没有在飞」两个条件缺一不可：编译超时是**平台负载的瞬时
现象**（实测 2026-12-27 最近 1000 条提交里 11 次编译超时，对应的 10 个
chunk **全部最终 Proved**，重试就成了），所以先让重试说话；而一旦这个块
空闲下来等重派，下一轮就会再拿 877 KB 的模块去撞同一条 300 s 上限 ——
这时候拆才划算。

不能只看「最新一条」：sweep 每 7~10 min 才采一次平台状态，而「超时发生」
到「重试被投出去」之间只有 ~2 min，只看最新一条会漏检（见 12.4 的代码注释）。

检测只能从**平台提交流**读，不能扫 CI 日志：chunk 作业用 `WAIT_SEC=0` +
`NOWAIT`，提交完就退出（runner 立刻放给下一个 chunk），平台的编译裁决
~300 s 后才到 —— 那时 job 早就没了，超时根本不会出现在 CI 日志里。

### 12.2 收口方式：wrapper，不动 link 的 sketch

拆完之后 link 仍然 import 原来那个 plain 20 块节点 ——
**分解树与义务口径一个字节都不变**。plain 节点的证明换成一个 921 B 的 wrapper：

```lean
  intro n hn
  rcases Nat.lt_or_ge b <half2.b0> with h | h
  · exact ..._kXXXXb_h1 b hb (by omega) (by omega) n hn
  · exact ..._kXXXXb_h2 b hb (by omega) (by omega) n hn
```

不用「link 的 sketch 改成 import 半节点」的理由：那要平台重验整条归约
（251 个 import，编译 ~150 s），还多一个「新旧两套 children 并存」的过渡窗口。
wrapper 只动 chunk 这一个节点，代价是一次几乎瞬时的提交。

半节点的定理就是 plain 定理按半段切分（hlo/hhi 各自 10 块），
`Nat.lt_or_ge` 分支后 `exact + omega` 直接对上：分支 1 拿到
「父 hlo + b < 半块界」，分支 2 拿到「半块界 <= b + 父 hhi」，
正好是各自半节点要的 hlo/hhi。

### 12.3 半节点用哪个池

拆块原因是**模块体积**，不是覆盖洞 → 半节点沿用原 chunk 同一个池
（ext6：fOK 15425888400、框架 `Def_RSFrame_lib`），只把块数减半。
若像覆盖洞场景那样改用 ext4（池 77383#，更窄），半节点反而可能出洞。

模块体积：20 块 ~810–880 KB → 10 块 ~440 KB，编译时间约减半。

### 12.4 代码落点

- `p2m_auto_split.py`
  - `scan_timeout_chunks()`：读平台提交流最新一条，认编译超时；
  - `ensure_split_timeout()`：建两个半节点 + 登记（`TIMEOUT_SPEC` = ext6）；
  - `wrapper_solution()` / `submit_wrapper_if_ready()`：取平台原始
    `formal_statement` 填上 wrapper 证明并提交；
  - `sweep_wrappers()`：与触发源**解耦** —— 任何拆块（含覆盖洞拆的）
    走到「半节点证完」都会自动把 plain 节点收口。
- `p2m_dispatch.py`：派工护栏 —— plain 节点已 Proved 时不再派半节点
  （省掉两个白跑的 10 块作业）。

### 12.5 与红线的边界

- **不重建 chunk plan**：拆块是按 chunk 的**局部替换**
  （`expand_split()` 本来就是替换语义），link 切分结构
  （8 link × 250 chunk × 5000 块）不动。
- 不重算证书、不改证明内容；半节点照常走 CI 的证书流水线。
- 不碰已收官战区（登记表按 part 隔离 + b0 校验）。

### 12.6 实测记录（2026-12-27，grp12 k2000 实跑）

在 part_11 grp12 的真实节点上跑完整条链路（不是模拟）：

| 时间(UTC) | 事件 | 证据 |
|---|---|---|
| 04:05:26 | 拆块：建两个 10 块半节点 | h1 tid `694dfa26…`、h2 tid `f34db125…`（平台发布 ~20 s） |
| 04:05:56 | 登记表 + plan 推上仓库 | `split_chunks_grp12p11.json`、`chunk_plan_grp12_p11.json` |
| 04:17 | CI 派工两个半节点并跑完 | 作业 `chunk (grp12_k2000b_h1, …, 60479980, 10, 15425888400, emit_cover20_tight_ext6.py)` |
| — | **模块体积腰斩** | h1 **426,221 B (416.2 KB)**、h2 **439,074 B (428.8 KB)**（20 块原本 810~880 KB） |
| — | 证书计算腰斩 | h1 46 s、h2 26 s（20 块 55 s） |
| 04:21 | 两个半节点 **Proved** | 提交后约 4 min（平台负载低时比 20 块更快） |
| 04:26:29 | CI 自动投 wrapper → **CE** | `Unknown identifier GoldbachSieve.survivors` + `Unknown identifier Finset.Icc` |
| 04:29:18 | 补 import 后重投 → **WA** | `Unknown identifier solution`（顶层定理名不对） |
| 04:32:26 | 修好后重投 → **ACCEPTED** | plain 节点 `grp12_k2000` → **Proved** |

两条平台侧硬约定（都是踩出来的）：

1. **平台的 `formal_statement` 只有题面、没有 import 头**。solution 文件必须自己写
   `import Mathlib` + `import Definitions.Def_GoldbachSieve`（`Finset.Icc` /
   `Membership.mem` / `Nat.lt_or_ge` / `GoldbachSieve.survivors` 靠这两个）。
2. **solution 文件的顶层定理必须叫 `solution`**（既有 chunk 产物
   `emit_cover20_tight_ext*.py` 就是这么写的），不能沿用题面里的全名，
   也不能包在 `namespace Richstein2001` 里 —— 否则判 WA。

结论：拆半 + wrapper 这条路是通的，而且**不碰 link 的 sketch**：
plain 节点在 link 的分解树上原封不动地变成 Proved（实测 `grp12_k2000` 在 s08 的
children 里状态为 Proved），link 的义务口径没有变化。
