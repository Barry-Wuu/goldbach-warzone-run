# grp17 战区提速改造（2026-12-17）

在 `goldbach-warzone-run` 基础上新增的一套「快 + 并行 + 可回归校验」实现，
用于 grp17（blocks 52640000-52679999，80 个 link × 25 个 chunk）批量攻占。

## 新增文件

| 文件 | 作用 |
|---|---|
| `p2m_fastfactor.py` | 纯 Python 的 `isprime` / `factorint`（Miller-Rabin 7 底数 + Brent-Pollard rho + 完全幂检测），替代 sympy |
| `p2m_gen_fast.py` | 就地把 `p2m_gen` 的 `isprime/factorint` 换成快实现（`sys.modules` 别名，模块级参数仍共享同一命名空间） |
| `p2m_block_cover_fast.py` | `p2m_block_cover_compact.py` 的快分解版，产物逐字节相同 |
| `p2m_chunk_pipeline_fast.py` | 20 块并行（默认 4 路）+ 快分解的 chunk pipeline，state 里记录 solution 的 md5 |
| `verify_sol.py` | **独立回放校验器**：解析 emit 出的 solution，重算每一步的掩码覆盖、fOK、Pocklington 阶条件、终点 pos/掩码与 finOK |
| `chunk_plan_grp17.json` | 本战区的 chunk → (theorem_id, B0) 映射（**不要用 `chunk_plan.json`**，会和 grp20 战区撞名互相覆盖） |
| `.github/workflows/chunks-grp17.yml` | `workflow_dispatch`，输入 `chunks`（JSON 数组） |
| `.github/workflows/chunks-grp17-slow.yml` | 同上但走旧的串行 + sympy pipeline，用于对照 |

## 提速效果

单 chunk（20 块）的证书阶段（生成 + 打包）：

| 方案 | 耗时 |
|---|---|
| 串行 + sympy（原 `p2m_chunk_pipeline_gen.py`） | ~270 s |
| 串行 + 快分解 | ~150 s |
| **4 路并行 + 快分解** | **~62 s** |

约 **4.3×** 提速；整 job 墙钟时间由平台验证主导（约 9 min），故总耗时从
~14 min 降到 ~10 min，稳态吞吐由 ~26 chunk/h 提升到 ~36 chunk/h。

## 等价性证据

* `factorint` 与 sympy 实现逐个比对：3299 个随机样本 + 4000 个真实 `q-1`（5.26e13 量级），**0 处不一致**。
* 同一块（52662100）分别用 sympy 语义版与快分解版生成 `p2m_block_52662100_walk23.json`，
  **md5 完全一致**（`9e9dd89ee4d76b8ed4b20e151e1836b2`）。
* 本地 `verify_sol.py` 对 20 块共 72894 条记录全量回放：掩码覆盖、证书阶条件、
  终点 pos/掩码、finOK 全部通过，0 异常（solution 989 KB < 1 MiB）。

## 新增坑位

1. **计划表文件名会撞车**：`chunk_plan.json` 同时被 grp20 战区使用，谁先 push 谁覆盖，
   表现为 CI 报 `KeyError: '<chunk>'`。本战区一律用 `chunk_plan_grp17.json`，
   pipeline 通过 `P2M_PLAN` 环境变量读取。
2. **并行分支别漏打包**：并行版必须「生成 walk 后**仍然**跑 `p2m_pack_tight23.py`」，
   否则 emit 阶段报 `FileNotFoundError: p2m_block_<B>_packed.json`。
3. **模块别名要就地替换**：`p2m_gen_fast` 用 `sys.modules[__name__] = p2m_gen` 就地改；
   若改成「复制函数对象到新模块」，`R_LIMIT / NPS_LIMIT / WITNESSES` 的设置会落到副本上，
   证书集合与原版不一致（会得到不同的 q 集）。
4. **Lean 的 `Nat.sub` 是截断减法**：`stepOK` 里的 `emask d (start - pos)`，
   当 `pos > start` 时 lo=0、`pos <= start` 时 lo=start-pos；本地回放校验器写反会导致全段误报。
5. **发布队列有积压**：一次 `POST /submit-problem` 25 条会进 publish 队列，
   节点没发布前 import 会报 *unknown import*，画 sketch 前务必确认 25 个 chunk 全部 PUBLISHED。
6. **sketch 的定理头别写错**：`(hlo : X <= b) (hhi : b < Y)`，少写 `b <` 会被 Lean 当成类型参数而 CE。

## 建议的稳态配置

* CI `max-parallel: 6`（平台同时只消化约 5 个 Lean 验证，再高会触发
  `ERROR: Verification timed out after 300s`）。
* 一批发一个战区（25 个 chunk），CI 约 40-60 min 跑完，平台队列不积压。
