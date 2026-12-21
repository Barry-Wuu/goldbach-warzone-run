# 证书直接进 definition + link 节点 import（2026-12-21）

## 结论先行

原来的流程是「先建 chunk 节点，再提交证明」，每个 20 块要 **2 次平台往返 + 2 段等待**。
改成 **definition 封装**：一个 definition 同时装下 20 块的证书数据**和**它的覆盖证明，
link 节点只写 import + 分派。实测三段耗时：

| 阶段 | 内容 | 实测耗时 |
|---|---|---|
| definition 发布 | 20 块数据 + 20 块 Pocklington 证明 | **121.9 s**（Chunk53887500 PUBLISHED） |
| link 节点 solution | import + 分派 + 一行 exact | **163.8 s** ACCEPTED（几乎全是平台固定开销） |
| （对比）旧流程 | 20 块数据内联进 solution 一次提交 | 155.5 ~ 326.2 s（且 500 块必超时） |

关键收益：**link 节点不再受 300 s 核验超时约束**。
500 块若内联进一个 solution，核验时间约 25 x 126 s ≈ 3150 s，必然超时；
拆进 25 个 definition 后，每包 121.9 s 各自在 300 s 内通过，link 侧只做组合，秒级完成。

## definition 体积限制（精确边界）

| 大小 | 内容 | 结果 |
|---|---|---|
| 960 708 B | 20 块 hex 证书（WalkH52129440） | PUBLISHED |
| 985 651 B | 21 块 hex | - |
| **1 031 461 B** | **22 块 hex** | **PUBLISHED（26.8 s）** |
| 1 048 643 B | 22 块 + 67 B 填充 | **FAILED**：`Source too large for token scanner: 1048643 bytes (max 1048576)` |
| 1 077 601 B | 23 块 hex | FAILED：同上 |
| 4 198 435 B | 4 MB 探针 | FAILED：同上 |

* **硬上限 = 1 048 576 B**，与 solution 同一上限（token scanner）。
* 超限是**词法扫描阶段**就拒绝，2~10 s 返回，不必等编译。
* 因此 hex 编码下单个 definition 最多 22 块（余量 17 115 B）。
* 一个 solution 可以 import 多个 definition —— 字节上限可由「多包」绕开，
  真正的时间上限才是每节点的实际瓶颈。

## 新增脚本

| 文件 | 作用 |
|---|---|
| `warzone_ci/make_def_pkg.py` | 把 emitter 产出的 20 块 solution 转成**含证明的 definition**（import 必须在文件最前，namespace 放在 import 之后） |
| `warzone_ci/make_link_sol.py` | link 侧 solution：import N 个 definition + 嵌套 `rcases Nat.lt_or_ge` 分派 |
| `warzone_ci/gen_def.py` | 纯数据 definition（无证明），用于体积探测 |
| `/workspace/.work/cert/pubdef2.py` | definition 发布器（参数化 title/NL，带重试） |
| `/workspace/.work/cert/defdaemon.sh` | 守护：某包 20 块数据齐了就自动打包+发布 |

## 平台 API 备忘

* `GET /theorems?q=<kw>&limit=N` —— **只有 `q` 有效**（`search`/`title`/`prefix`/`filter` 都被忽略）。
* `GET /definitions?q=<kw>` —— 查 definition 目录。
* `GET /publish-jobs/<job_id>` —— 发布任务状态。
* definition 命名不能带点（`MCodeTest.x` 报 400）；同名重复发布报 409。

## 目标节点

**part_4 grp23 s16**，块区间 **[53887500, 53888000)**（500 块 = 25 个 20 块包）：

* theorem_id `0937760e-5770-548a-b7c7-cad301e05a71`
* 名称 `Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp23_s16`
* preamble `import Definitions.Def_GoldbachSieve` + `import Mathlib.Algebra.Ring.Parity`
* 相邻 s15 = [53887000, 53887500)

## 计时教训

同一份 20 块证明的核验耗时实测 **155.5 / 187.1 / 305.3 / 326.2 s**（并发负载下）。
**单次计时不能用来做 A/B 对比**——此前据此判定「阶乘字面量」「自适应窗口」「2-bit 窗口」
三个框架变体「变慢」全部是噪声，相关结论作废。
