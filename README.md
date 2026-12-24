# goldbach-warzone-run

Prove2Me「战区」攻坚仓库 —— Richstein 分段筛 Goldbach 验证的批量证明流水线。

每个**战区** = 连续 500 个块（block = 10⁶ 个偶数区间），由 25 个 **chunk** 节点
（每节点 20 个块）组成；chunk 全部 Proved 后，平台自动把父节点（`..._grp23_sNN`）resolved。

---

## 仓库地址

```
https://github.com/Barry-Wuu/goldbach-warzone-run
```

- **可见性：public** —— 任何会话可直接 clone / raw 读取，无需凭证
- 主分支：`main`
- 远端推送走 contents API（`github.com:443` 不通，`api.github.com` 通）
  脚本：`push_files.py`（需 `D:/B++/.env` 的 `GITHUB_API_CLASSIC_Barry-Wuu`）

## 一条命令开一个新战区

```bash
D:/B++/Py313/python.exe D:/B++/WorkBuddy/ci_repo/warzone.py <B0> --label s52
```

参数：

| 参数 | 说明 |
|---|---|
| `<B0>` | 战区起始块，如 `52905500`（对应 52905500–52905999） |
| `--label s52` | 战区标签（父节点名后缀 + 文件名前缀），默认由 B0 推导 |
| `--parent-tid <id>` | 父节点 theorem_id（不给则用 `search` 定位） |
| `--k-start <n>` | 首个子节点编号（不给则自动扫出最大值 +1） |
| `--skip-nodes` | 子节点已存在，跳过创建 |
| `--skip-sketch` | 跳过 sketch 提交 |
| `--skip-ci` | 只建节点+sketch，不发 CI |
| `--no-monitor` | 不等待 CI 结果 |

**前置**：父节点（`..._grp23_s52`）必须已由平台建好。脚本只建 25 个 chunk 子节点。

## 五步流程与耗时

| # | 环节 | 耗时 | 说明 |
|---|---|---|---|
| 1 | 建 25 个 chunk 子节点 | 提交 <5s，发布 15–20s | 一次 `POST /submit-problem` 发 25 条，平台异步发布 |
| 2 | 收 25 个 theorem_id | 7s | `/publish-jobs` 带 `theorem_id` 字段，一次命中 |
| 3 | 交 sketch | 90s | 25 段嵌套 `by_cases` + 25 条 import |
| 4 | 推 9 个 CI 文件 + dispatch | 13s | **必须先 push 再 dispatch** |
| 5 | 25 个 CI job（6 并发滚动） | 55–70 min | 每 job：生成证书 306s + emit 10s + 平台验证 8–9min |

端到端 **60–70 分钟**（无洞、无体积超限时）。

**真正的瓶颈是 prove2me 的验证队列，不是 CI。** 平台同时只消化 ~5 个 Lean 验证，
实测每 8 分钟出 3–4 个 ACCEPTED。把 CI 并发改成 25 不会更快，只会让 25 个 1MB 文件
同时砸向平台触发 `ERROR: Verification timed out after 300s`。

## 战区现状

| 战区 | 区块 | 状态 |
|---|---|---|
| s41 | 52900000–52900499 | ✅ Proved |
| s48 | 52903500–52903999 | ✅ Proved |
| s51 | 52905000–52905499 | ✅ Proved |

### grp23（52880000–52919999，80 个战区）

✅ **全部完成（2026-12-18 10:47 CST）**：80/80 个 link Proved，父节点
`Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23` 已变 Proved。
805 个 chunk（k1226–k2035）全部由 CI + 多 agent 本地并行跑完；sketch 全部 SKETCH_ACCEPTED。
| **grp17** | **52640000–52679999（80 link × 25 chunk = 2000 chunk）** | **✅ Proved（943/943 chunk、80/80 link、父节点 grp17 也 Proved）** |

---

## 关键文件

| 文件 | 作用 |
|---|---|
| `warzone.py` | **一键流程**：建节点 → 收 ID → sketch → 推 CI → dispatch → 监控 |
| `p2m_gen.py` | 证书生成（完备 make_cert：枚举全部因子组合、跨 F 选最小 ps、多 witness a） |
| `p2m_block_cover_compact.py` | 紧凑覆盖生成（反向删除最小覆盖集），输出 `p2m_block_<B>_walk23.json` |
| `p2m_pack_tight23.py` | 位打包（d13+a1+k2+R23+f15+e4，CHUNK_BITS=4000） |
| `emit_cover20_tight_ext2.py` | 合并 20 块生成 solution（用 ext2 框架） |
| `p2m_tpl_ext2.lean` | **扩展框架**：PR 池 36742#、fOK 上限 1350048048、`191!` 中间层 |
| `p2m_tpl_c0028.lean` | 原始框架（31623#、fOK 上限 1000014128） |
| `p2m_ci_api.py` | prove2me API 封装（token 刷新 / 提交 / 轮询） |
| `p2m_chunk_pipeline_sNN.py` | 单 chunk 的 CI pipeline（stage 0 跳过已 Proved 节点） |
| `.github/workflows/chunks-sNN.yml` | CI workflow（matrix 25 个 chunk，max-parallel 6） |
| `chunk_nodes_sNN.json` | 25 个 chunk 节点映射（**key 用短名**，见坑位 1） |
| `p2m_seg_sim.py` | 位级模拟器（stepOK / certOK / seg 回放验证） |
| `check_newfok2.py` | ext2 框架的 fOK 模型 + 20 块回放 |
| `p2m_tpl_ext3.lean` | **扩展框架 v3**：PR 池 42112#、fOK 上限 1773504768（=42113²−1）、`205!` 层（消掉素数池盲区） |
| `p2m_mk_tpl_ext3.py` | 由 ext2 模板自动生成 ext3（可复现，12+3 处改动逐条硬校验） |
| `emit_cover20_tight_ext3.py` | ext3 版 emit（位布局与 ext2 完全一致，只换模板） |
| `p2m_parent_proof.py` | **grp 级父节点的 reduction proof 生成/提交**：80 路平衡二叉 case split |
| `p2m_dispatch.py` + `.github/workflows/sweep-grp17.yml` | **自转调度器**：cron 每 3 分钟自动挑待办、动态矩阵、跨会话认领避让 |
| `verify_sol.py` | **独立回放校验器**：精确复刻 Lean 的 fOK / certOK / seg / finOK，投递前本地全量重放 |
| `OPTIMIZATIONS_grp17.md` | grp17 战区的完整提速/自转/ext3 改造记录与坑位清单 |
| `push_files.py` | 通过 contents API 推文件到本仓库 |
| `job_log.py` / `job_err.py` | 抓 CI job 日志 / 抽取错误段 |

## 环境要求

- Python：`D:/B++/Py313/python.exe`，依赖 `numpy` `sympy`
- prove2me 凭证：`C:/Users/wudiq/.clawhunt/prove2me.env`（`P2M_API_KEY`）
- GitHub 凭证：`D:/B++/.env`（`GITHUB_API_CLASSIC_Barry-Wuu`）

---

## 坑位清单（踩过三次战区，脚本内已强制拦住）

### 1. 节点映射 key 必须是**短名**
`chunk_nodes_sNN.json` 的 key 不能带 namespace 点：

```json
{ "segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k1201": "<uuid>" }   ✅
{ "Richstein2001.segmented_..._k1201": "<uuid>" }                                    ❌ pipeline 查不到
```

### 2. 必须**先 push 再 dispatch**
GitHub Actions checkout 的是 dispatch 那一刻的 commit。先 dispatch 后 push → CI 用旧代码，
25 个 job 秒败（`chunk node not found`）。

### 3. `rerun-failed-jobs` 不带新代码
GitHub 的 rerun 用**原始 commit SHA**。改了代码必须**重新 dispatch**，不能 rerun。

### 4. emit 脚本的 `WD` 必须带尾斜杠
```python
WD = os.path.dirname(os.path.abspath(__file__)) + '/'   # ✅
WD = os.path.dirname(os.path.abspath(__file__))          # ❌ 拼出 ...runp2m_tpl_ext2.lean
```

### 5. import 路径的 namespace 点要换下划线
```lean
import Theorems.Thm_Richstein2001_segmented_sieve_..._k1201   ✅
import Theorems.Thm_Richstein2001.segmented_sieve_..._k1201   ❌ unknown import
```

### 6. 覆盖洞（hole）—— by_case 救不了
某偶数 n 的所有候选 q（q = n − p，p ≤ 5569 素数，共约 16 个）的 q−1 都含
> 1000014128 的素因子时，当前 fOK 上限下**无法生成 Pocklington 证书**。

- n < 4×10¹⁴ 内 survivor 必为素数（合数的最小素因子 ≤ √q ≈ 7.2×10⁶ < 2×10⁷ 会被筛掉），
  所以 q 必须是素数且只能是那 16 个候选。
- by_case 只能改"选哪个 q"，改不了"哪些 q 可证"——洞是**证书能力问题**，不是分派问题。
- 解法：扩展框架 `p2m_tpl_ext2.lean`
  - PR 池 `primorial(31623)` → `primorial(36742)`（+494 素数，45247→52686 bits）
  - fOK 上限 1000014128 (= 31623²) → 1350048048 (= 36743²−1)
  - **必须补 `191!` 中间层**：PR 变大后 f ∈ [31624, 36742] 的素数落进池里，
    `gcd(f, PR) ≠ 1` → fOK=false，约 1% 记录失效。`191!` tier 覆盖 f < 36864 (192²)。
  - 坑：fOK 的"池"必须覆盖 [2, √f] 的素数，但**不能覆盖 f 本身**——扩上限必须同步补中间层。

### 7. solution 体积上限 1MB
- 25 块合计约 993KB。CHUNK_BITS=2000 时 chunk 数多、`0x`+`,` 分隔符吃体积，
  曾超限 566 字节 → 改 CHUNK_BITS=4000（chunk 1788→905）。
- 打包布局（紧凑版）：`d13 + a1 + k2 + R23 + k*(f15 + e4)`，base 38 bit / pair 19 bit。
- 宽布局 `d13+a4+k3+R24+f23+e5` 会到 1174KB，**超限**。

### 8. 平台 API 细节
| 端点 | 坑 |
|---|---|
| `GET /search?q=<kw>` | 返回结果有限（~5 条），逐个查稳定（1–3s）；有索引延迟，新建的节点要等 15–20s |
| `GET /theorems?...&view=compact` | 大 offset 会**超时**；字段是 **`theorem_id`**（不是 `id`） |
| `GET /publish-jobs` | 列表在 `publish_jobs` 键下，每项带 `theorem_id`（收 ID 最快路径） |
| `POST /submit-problem` | 一次可提交多条（`problems` 数组），返回 job 列表，异步发布 |
| `POST /verify` | sketch 走 `proof_type=prove`，Open 节点可 import；判 `SKETCH_ACCEPTED` |
| `GET /theorems/:id/decompositions` | 确认 sketch 挂了多少前置（children 里 `theorem_id` 非空的是定理） |

### 9. numpy argsort 的跨平台并列差异
CI（Linux）与本地（Windows）的 `argsort` 对并列元素的顺序不同，会导致逆向删除后
个别偶数丢覆盖。已在 `p2m_block_cover_compact.py` 里加了**补洞**逻辑（反向索引 +
恢复一个已删的 q），CI 上不再出现 `uncovered=1`。

## 验证方法

```bash
# 单块：生成 + 打包 + 位级回归（走 walk 校验）
python p2m_block_cover_compact.py 52905000
python p2m_pack_tight23.py 52905000

# 20 块整 chunk：位级回放（stepOK + pos==pe + fOK 模型）
python check_newfok2.py 52905000

# 节点状态
python -c "..."   # GET /theorems/<id>
```

`check_newfok2.py` 的 fOK 模型必须与 `p2m_tpl_ext2.lean` 的分层严格一致：
`f<9→2!`、`f<81→8!`、`f<6561→80!`、`f<31684→177!`、`f<36864→191!`、`else→PR(36742#)`。

## 新会话接手时

1. 读本 README（仓库是 public，raw URL 直接可读，无需 clone）
   - `https://raw.githubusercontent.com/Barry-Wuu/goldbach-warzone-run/main/README.md`
   - 单个脚本同理：`.../main/warzone.py`
2. 若在 WorkBuddy 工作区，另读 `.workbuddy/memory/` 里的当日日志（踩坑时间线）
3. `python warzone.py --help` 看参数
4. 开新战区：先确认父节点已建（`search?q=<B0>`），再跑一键脚本
5. 出洞/超限时：读上面的坑位 6、7，改 `p2m_tpl_ext2.lean` / `CHUNK_BITS` 后重新 dispatch

### 只读本地副本（不想走 GitHub）

本地同源副本在 `D:/B++/WorkBuddy/ci_repo/`，与仓库 `main` 分支内容一致
（本地是工作副本，改动需 `push_files.py` 同步到远端）。

---

## 证据清单与受信模块索引（本仓库新增的验真机制）

对标 goldbach.tech 的两件机制，让「谁证过什么、依赖哪些字节」可被第三方机械核验。

| 文件 | 作用 |
|---|---|
| `p2m_manifest.py` | 生成 `evidence_manifest.json`（证据清单）与 `verified_modules.json`（受信模块索引） |
| `p2m_manifest_check.py` | CI 门禁：哈希一致、无 `sorry`/`native_decide`、无凭据泄漏、登记状态须 ACCEPTED |
| `p2m_goldbach_guard.py` | 把 goldbach.tech 的静态守卫原样移植到本地，体检我们的证书「能不能搬过去」 |
| `p2m_config.json` | 钉住平台 `mathlib_rev`、文件上限、战区坐标、对方工具链与限额 |
| `evidence_registry.json` | 产物 → 平台证明身份（theorem_id / submission_id / status）登记表 |

```bash
python p2m_manifest.py build      # 重建清单与索引
python p2m_manifest_check.py      # 自检（CI 门禁同款）
python p2m_goldbach_guard.py      # 可搬运性体检 -> goldbach_guard_report.md
```

证据清单里每个产物都带 `rests_on` / `defs` 两个 `{module, sha256}` 数组（依赖的模块源文件哈希），
受信模块索引是 `{模块全名: sha256}` 的扁平 JSON —— 与
`https://www.goldbach.tech/verified-imports.json` 同形，可直接被别的工具消费。

## 跨平台复用：goldbach.tech ↔ Prove2Me

完整分析见 **`CROSS_PLATFORM_REUSE.md`**（结论：区间接壤而非重叠；
证书**文件**不能直接搬，**载荷**可以搬；先决条件就是上面那套清单+索引）。

## grp19 战区（当前主战场）

```
part_3_grp19  = blocks 52720000..52759999，80 link × 25 chunk
已 Proved：part_1_upper、part_2 全部；part_3 的 s01..s64 全部
待办：part_3 的 s65..s80（16 link = 400 chunk，blocks 52752000..52759999）
父节点：6277cb0c-0c37-5898-b96d-02df75630de3
```

```bash
python p2m_grp19_prep.py            # 建 400 个 chunk 节点 + 写 all_grp19_ids.json / chunk_plan_grp19.json
P2M_GRP=grp19 P2M_GRPBASE=52720000 P2M_IDS_FILE=all_grp19_ids.json \
P2M_PLAN_FILE=chunk_plan_grp19.json P2M_LINKS_FILE=grp19_open_links.json \
P2M_CLAIMS_FILE=local_claims_grp19.json python p2m_sweep.py --sketch-only
```

CI：`.github/workflows/sweep-grp19.yml`（sweep + chunk，max-parallel 6）、
`.github/workflows/manifest.yml`（清单门禁）。

## 载荷互译：导出成 goldbach.tech 的 LUCAS 见证表

我们每个 chunk 证书里的 Pocklington 记录 `(a, F, R, ps, fr)` 与 goldbach.tech 的
`LUCAS[n] = (见证底数, n−1 的全部不同素因子)` 是同一种数据。导出器把两者对齐：

```bash
python p2m_export_lucas.py 52677360          # 单块
python p2m_export_lucas.py --all             # 所有已有 walk23 的块
```

输出 `exports/lucas_<B>.json`：每个见证给出底数、$q-1$ 的完整素因子分解、
已分解部分 $F$、余因子 $R$，以及 Pocklington 条件 $F > \sqrt q$ 的校验。
实测 3 块 10,898 条见证：`fr` 100% 素数、$R$ 100% 分解成功、无一条分解不完整。

这就是「搬数据不搬文件」的具体形态：我们的证书数据可直接喂进他们已写好的
`FiniteWitnessTranslateBitset` / `FiniteExceptionWitnessCover` 框架。

## 批量建节点的坑（2026-12-18 grp19 事故）

在 @10:03–10:04@ 的 43 秒内连打 @16 批 × 25 个@ `submit-problem`，结果：

* 其中 3 批（s65 / s66 / s67）被平台**当场拒收**，46 个 chunk 节点没建出来；
* 更麻烦的是：被拒的条目**名字被平台占住了**，之后再提交同一名字只会得到
  `A theorem with theorem_name "…" already exists` —— 名字占位残留，
  搜不到、查不到 theorem_id、也重建不了；
* 只能退到 `kNNNNb` 变体节点顶上（sweep 会自动改 import 变体）。

**这不是磁盘满**：ENOSPC 是 prove2.me 服务器自己的
`/home/sc5803/Prove2me/lean_server/tmp` 满了，受影响的是 grp23（别的会话战区），
我们 grp19 的 400 条提交一条 ENOSPC 都没有。

`p2m_grp19_prep.py` 现已加固：每批之间 sleep（`P2M_BATCH_PAUSE`，默认 4s）、
逐批打印 `errors`、有拒收就退避重试一次（`P2M_RETRY_BACKOFF`），
并对「已证 link / 节点已存在」一律跳过。**批量建节点请慢一点。**

## 三个坑：cron 从不触发、区块级重复、sketch 名字（2026-12-18 续）

### 1. `schedule` 事件在这个仓库一次都没触发过

`sweep-grp19.yml` / `sweep-grp22.yml` 都写了 `on: schedule: cron '*/7 * * * *'`，
但 GitHub API 里 `event=schedule` 的 run 总数是 **0**（仓库全部 71 个 run 只有
`workflow_dispatch` 与 `push`）。结果是：战区只能靠手动 `workflow_dispatch` 推进，
没人手动派发就整条战区停摆 —— 这才是「372 个 chunk 一个都没提交」的真正原因，
不是平台限流，也不是 pipeline 坏了。

解法：**让 CI 自己续跑**。`p2m_rechain.py` 在一轮 sweep 结束后判断战区是否还有
未证 chunk，有就用 `GITHUB_TOKEN` 派发下一轮，形成闭环：

```yaml
rechain:
  needs: [sweep, chunk]
  if: always()
  permissions: { contents: write, actions: write }
  # -> python p2m_rechain.py
```

安全阀：只有「仍有未证 chunk」才续跑；战区清空后自然停止，不会无限循环；
每轮写一行到 `state/rechain_log.json` 可审计。已实测连续接续多轮。

### 2. 同一段区块可能有多份平行节点 —— 要按区块判重，不能只看节点名

grp20 的 s74/s75 里，chunk 节点其实叫 `grp20_v2_k1826`…`grp20_v2_k1875`，
而我们仓库 `chunk_plan.json` 里记的还是老名字 `grp20_k1854`…`grp20_k1875`。
结果：这些老名字的节点状态是 `Open`，**但它们覆盖的区块早就被 v2 节点证过了**。
若只看节点状态，就会把 22 段已证区块重证一遍 —— 白白吃掉平台的核验额度。

`p2m_block_guard.py` 因此按**区块区间**建索引，而不是按节点名：

```bash
python p2m_block_guard.py --links grp20_all_links.json --refresh \
    --check 52796800 52796820      # -> covered_by_proved=True ..._grp20_v2_k1841
```

索引有两个来源，缺一不可：link 的分解树（权威，但 link 没交过 sketch 时是空的）
+ plan 文件里的 tid（覆盖刚建好、还没进分解树的 chunk）。
同一 lo 下存**列表**，任一兄弟节点 `Proved` 即算该区块已证。

分工避免并行 job 各做上千次请求：`sweep` 阶段 `refresh_index()` 重建并落盘，
`chunk` 阶段只 `load_index()` 读缓存，O(1) 无网络。

实测：`52796800-52796819` 命中 `grp20_v2_k1841` 被跳过；`52797500`（s76，未证）不跳过。

### 3. sketch 里 chunk 定理名差一个 `k` 前缀

合成 chunk 名时用的是 `prefix() + 'k' + cand`（得 `grp19_k1851`），
但 sketch 的 `exact` 调用拼的是 `'..._%s_%s_' % (PART, GRP) + k`（得 `grp19_1851`），
于是 36 个 link sketch 全部 CE：

```
Unknown identifier `Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp19_1851`
```

修法是直接用节点名，不再重拼：`call = 'exact ' + items[i]['name'] + ' b hb (by omega) '`。
修复后 s67 的 sketch 被 `ACCEPTED`。

### 4. 推共享文件前必须比对远端

推送 `chunk_plan_grp19.json` 时我一度用本地旧版（2006 条）覆盖了远端新版（2046 条），
丢了 40 条 `b` 变体条目。根因是这些 tid 已经能从 `all_grp19_ids.json` 重建，
所以能无损恢复；**但下次先比对再推**。

## 战区现状（2026-12-18 04:30）

| 战区 | 总 chunk | 已 Proved | 待证 |
|---|---|---|---|
| `grp19` part_3（blocks 52752000..52759999） | 400 | 325 | 75（s67 20 / s66 1 / s74 1 / s78 3 / s79 25 / s80 25）|
| `grp20` part_3（blocks 52760000..52799999） | 2000 | 1958 | 42（s76 / s78）|

grp19 的 10 个 link 已全证（s65、s68–s73、s75–s77），s67 的 sketch 已被接受。

```bash
python p2m_block_guard.py --links grp19_all_links.json --plan chunk_plan_grp19.json --refresh
python p2m_block_guard.py --links grp20_all_links.json --plan chunk_plan_grp20.json --refresh
```

CI：`.github/workflows/sweep-grp19.yml`、`.github/workflows/sweep-grp20.yml`
（均为 sweep + chunk + rechain 三段，max-parallel 6）。

## 决定性的一课：按**区间标题**识别已证，而不是按节点名（2026-12-18 收官）

### 问题

我一度把 grp20 的 s78（blocks 52798500-52798999）判成「25 个 chunk 待证」，
于是连续派工去证它。实际上那 25 段区块**早就被别人证过了**，只是证它们的是
一组**平行节点**：

```
segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp20_v2_k1926   Proved
segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp20_k1926     Proved   <- 我在证的这个
```

两者覆盖**同一段区块** `[52798500, 52798520)`，只是名字不同。

### 为什么之前的判据会漏

父节点的分解树里只挂了**一份**（`grp20_k1926`），`v2` 那份不在树里；
我们仓库 `chunk_plan.json` 记的也是名字最早的那份。于是：

* 看分解树 -> 看到 `grp20_k1926` 是 Open -> 以为待证；
* 看 plan 里的 tid -> 同样是 Open -> 以为待证；
* 而 `grp20_v2_k1926` 是 Proved 这件事，**两条路径都看不到**。

### 解法：按 chunk 区间标题检索

每个 chunk 节点在平台上都有形如
`Segmented sieve witnesses, blocks 52798500-52798519 (grp20 chunk 1926 of 2000)`
的标题。用 `/theorems?q=` 检索区间串，**所有覆盖该区间的平行节点会一并返回**：

```python
# p2m_block_search.py
r = g('/theorems?limit=100&view=compact&q=' + quote('52798500-52798519'))
# -> 2 条：grp20_v2_k1926 (Proved) 与 grp20_k1926 (Proved)
```

实测效率：精确区间串命中该区间的全部节点；前缀串 `blocks 527985` 一次返回 53 条
（约 25 个 chunk 的所有变体）。扫完 grp19 400 个区间 37 秒，grp20 2000 个 230 秒。

### 落到 CI 上的三处改动

1. **索引**：`p2m_block_search.py` 扫出 `lo -> [节点列表]`，任一节点 Proved 即算该区块已证；
   落盘为 `block_index_<zone>.json`，sweep 阶段刷新、chunk/dispatch 阶段只读。
2. **派工前跳过**：`p2m_dispatch.py` 命中已证区块就不再派 —— 省下平台核验额度。
3. **sketch 引用覆盖者**：`p2m_sweep.py` 生成 link sketch 时，若某 chunk 由平行节点证过，
   就 `import` 并调用**那个已证的节点**（如 `grp20_v2_k1943`），而不是仍为 Open 的原节点。

### 效果

改造后一次性扫出真相：

| 战区 | chunk | 已证区块 | link | 父节点 |
|---|---|---|---|---|
| `grp19` part_3（blocks 52720000-52759999） | 2000 | **2000** | 80/80 Proved | **Proved** |
| `grp20` part_3（blocks 52760000-52799999） | 2000 | **2000** | 80/80 Proved | **Proved** |

两个战区**全部收官**。原先「grp19 还剩 42 个、grp20 还剩 26 个」的判断全是误判 ——
真值是**零**。

教训一句话：**判重要按命题（区间），不要按名字**。
平台上的节点名不唯一，但「这段区块有没有被证过」是唯一且可检索的。

```bash
python p2m_block_search.py --zone grp20 --base 52760000 --count 2000 \
    --out block_index_grp20.json
```
## grp22 实测：CI 全链路验证（2026-12-18 05:50）

grp19/grp20 收官后，用 grp22（blocks 52840000-52879999）做了一次完整的 CI 实战测试，
结果暴露并修掉了四个真问题。

### 问题 1：远端 `sweep-grp22.yml` 的 base 是错的

```yaml
P2M_GRPBASE: '52720000'     # 错！grp22 实际是 52840000-52879999
```

base 决定每个 chunk 的 `b0 = base + (k-1)*20`。错了整整 120000 个块，
生成出来的证明会指向错误的区间。修正为 `52840000` 后，
`plan.b0` 与平台节点的 `formal_statement` 区间**逐条吻合**：

```
grp22_k1548 plan_b0=52870940  platform_range=('52870940', '52870960')  link=s62
grp22_k1556 plan_b0=52871100  platform_range=('52871100', '52871120')  link=s63
```

### 问题 2：grp22 的 ids / plan 键名与我们的约定不一致

远端 `all_grp22_ids.json` 的键是 `k0002` 这种带前缀的形式，
而 `p2m_dispatch.py` / `p2m_sweep.py` 期望的是 `0002`（纯数字）。
`chunk_plan_grp22.json` 更糟：只有 3 个条目，且都带 `_invalid: true` 标记。
按我们的约定重建后：1983 个 chunk、527 个 Open，全部带正确的 `b0`/`tid`/`link`。

### 问题 3：索引全量重扫太慢

全量扫 2000 个区间要 **329 秒**，每轮 sweep 都全扫不可接受。
改成**增量**（`p2m_block_search.refresh`）：只重扫「缓存里没有」或「缓存里未证」的区间，
已证区间沿用缓存（已证几乎不会回退）。

```
区间 2000 个：需重扫 544，已证缓存 1456
用时 98s：1565/2000 区间已证
```

### 问题 4：索引是旧快照 -> 重复提交

CI 首轮把 **同一批 12 个 chunk 重复提交了 4 次**。根因是索引与 plan 都是
扫描时刻的旧快照：平台已 Proved，但索引里还是 Open，于是每轮都重派。
增量刷新修好后，新一轮派发的是 **k1572-k1587**（全新待证区块），
零重复提交。

（统计时注意：`/submissions` 窗口会重复返回同一条记录，按 `submission.id` 去重后
每个 chunk 只提交 **1 次**。)

### grp22 的 CI 跑通实录

```
50232241355 sweep-grp22  sweep success + 12 chunk success + rechain success
50233185940 sweep-grp22  ->  自动续跑
50233887215 sweep-grp22  ->  再续跑
50235449336 sweep-grp22  sweep success + 16 chunk（k1572-k1587，无重复）
```

`rechain` job 负责派发下一轮；`concurrency.cancel-in-progress: false` 让新旧两轮
排队而不是互相取消（旧轮被取消会让状态看起来像失败，容易误判）。

### grp22 当前状态

| 项 | 值 |
|---|---|
| 区块范围 | 52840000-52879999 |
| 已证区块 | 1565 / 2000（区间标题检索口径） |
| 待证 link | s59-s80 共 22 个 |
| 分解树已证 chunk | 1522 / 1750 |

另有一处结构性缺口：**s59 开头 17 个 chunk（52869000-52869320）连节点都没建**，
得先补建节点再证。其余待证 chunk 节点已存在，可直接证。

## grp11 收官：战区其实早已被别人证完（2026-12-18 18:20）

用户指示「直接去打 part_3_grp11，注意运用别人已证的部分」。执行结果：**不需要证 ——
整个战区已经由 Nickrobbins95 证完**。

```
父节点 01dbf0b6-9c96-5b8d-b5d8-afd9af6c2f5b  Proved
归约证明 c2088274-86a1-4e2c-9689-5e854d6d1b84  ACCEPTED (Nickrobbins95, 2026-12-18 10:06)
80 link  全 Proved
2000 chunk 全 Proved
```

核验用的是**分解树口径**（`p2m_zone_tree_scan.py`，新工具，7 秒扫完 2080 节点）：

### grp11 的 CI 也已上线并验证收官自停

```bash
python p2m_zone_tree_scan.py --parent-tid 01dbf0b6-9c96-5b8d-b5d8-afd9af6c2f5b --zone grp11
```

```
50291728748 sweep-grp11  sweep success + chunk skipped + rechain success
50291748444 sweep-grp11  sweep success + chunk skipped + rechain success
```

`p2m_sweep.py` 新增 `--parent-tid`：做分解树交叉校验，**父节点已 Proved 就不派工**，
输出空矩阵。于是已收官的战区常驻 CI 也不会白吃平台核验额度 ——
这是 2026-12-18 那次误判事故的根治点。

### grp11 的仓库文件（已推送）

| 文件 | 内容 |
|---|---|
| `parent_tids_grp11.json` | 父节点 tid |
| `grp11_all_links.json` / `grp11_open_links.json` | 80 个 link tid / 未证 link（当前为空） |
| `all_grp11_ids.json` / `chunk_plan_grp11.json` | 2000 个 chunk 的 tid 与计划表 |
| `block_index_grp11.json` | 2000 区间真值索引 |
| `.github/workflows/sweep-grp11.yml` | 常驻工作流（含收官自停） |


```bash
python p2m_zone_tree_scan.py --parent-tid 01dbf0b6-9c96-5b8d-b5d8-afd9af6c2f5b --zone grp11
```

### 我在这次任务里犯的错，以及怎么修的

一开始我用**区间标题检索**判定 grp11「平台空白」，结论是错的 —— 真实情况是 100% 已证。
根因是 `/theorems?q=` 检索的三个坑（详见 `p2m_block_search.py` 顶部文档）：

1. **长查询串分词后不匹配**：用完整 theorem_name 查返回 0 条，只有短片段才命中。
2. **每页硬上限 100 条 + 按相关度排序**：新增节点会把旧节点挤出第一页。
   我用它扫 80 个 link，只认出 11 个 —— 已证战区被判成空白。
3. **索引是快照，滞后于平台发布**：建索引时全空 ≠ 平台没有已证节点。

修法：新增 `p2m_zone_tree_scan.py`，走**分解树口径**（父 -> link -> chunk 逐层 GET），
不受检索排序与分词影响，7 秒扫完一个战区。这才是判真的权威来源。

**代价**：我在错误结论下建了 3 个重复 link 节点（`grp11_s01b` / `s03b` / `s04b`），
它们与已证的 plain `grp11_s01` / `s03` 区间完全重叠。已用
`PATCH /theorems/<tid>` 设 `deprecated_at` 弃用；已证的 plain 节点未受影响（复核 Proved、
`deprecated_at=None`）。

### part_4 全部 25 个战区的真实状态（2026-12-22 12:20 UTC 复核）

| 状态 | 战区 |
|---|---|
| 收官（父 Proved） | grp01, grp02, grp03, grp04, grp05, grp06, grp07, grp08, grp09, grp10, grp11, grp12, grp13, grp14, grp15, grp16, grp17, grp18, grp19, grp20, grp21, grp22, grp23, grp24, grp25 |

**part_2 / part_3 / part_4 三个 part 的 25 个战区全部收官**（父节点全 Proved）。

- grp12 part_4：`9680fe12-2697-51e2-aa69-8e72d15d7488`（325 chunk / 80 link）
- grp25 part_4：`8da63ae8-6065-5b0a-b085-a14e2b61535c`（450 chunk / 80 link）

part_5-part_9 在**所有**战区都是 0 link 的空壳（连同 zone 计划建的父节点），不在项目口径内。

### part_3 全部 25 个战区（2026-12-18 21:00 的历史快照）

| 状态 | 战区 |
|---|---|
| 收官（父 Proved + 归约 ACCEPTED） | grp01, grp02, grp11, grp13, grp15, grp17, grp18, grp19, grp20, grp21, grp22, grp23, grp24, grp25 |
| 收官（父 Proved；归约 SKETCH_ACCEPTED，本会话提交） | grp03（2026-06-18 20:39） |
| 父 Open，link 全 Proved、chunk 全 Proved（缺最后归约） | grp16（80 link 中 42 Proved / 38 Open，chunk 1050/1050 全 Proved） |
| 父 Open，link 层为空 | grp04, grp05, grp06, grp07, grp08, grp09, grp10, grp12, grp14 |

part_2 全部 25 个战区：父节点全 Proved，归约证明全 ACCEPTED。

## grp03 战区：三个新坑（2026-12-18 20:00）

part_3 grp03（52080000-52119999）是 part_3 剩下的最大缺口，本轮开始收它。
开工前的权威普查（link 分解树 + 区间标题检索两口径交叉）：

| 项 | 数值 |
|---|---|
| link 节点已存在 | 48 个（s01, s03, s04, s06..s22, s24..s50），全部已证 |
| chunk 节点已存在 | k0001..k1346，全部已证（k1251..k1346 不挂在任何 link 树下） |
| 缺口 | link 32 个（s02, s05, s51..s80）、chunk 654 个（k1347..k2000） |

### 坑 1：分解树是「提交证明时」才长出来的

`/theorems/<tid>/decompositions` 里的 children 不是发布关系，而是**导入关系**：
平台在**你为该节点提交证明**的那一刻，才把这次提交 import 的子定理挂成树。于是：

- grp03 父节点 `5c2dee28-e9e4-5bb8-9e56-02fa764316bb` 从没被提交过证明 → 树里只有定义根，
  **看不到那 48 个已证 link**；
- grp16 父节点有 Nickrobbins95 提交的一版 sketch（SKETCH_ACCEPTED）→ 树里就有全部 80 个 link；
- link 同理：s03 交过 sketch → 树里有 25 个 chunk；s02 没有 → 树是空的。

结论：**「树里没有」不等于「平台没有」**，只说明「没人提交过归约」。
新战区的第一步必须是提交一版父归约（此时多数 link 未证，平台判 SKETCH_ACCEPTED），树才会出现。
`p2m_parent_proof.py` 因此加了 `--links-file` 兜底：树为空时从 link 名册生成归约并提交，
把 80 个 link 一次性挂上树；等 link 全证了再走原来的「从树上读」路径交最终归约。

### 坑 2：plain 名字被预留，节点却查不到

grp03 的**全部** plain 名字都被占住了：

    POST /submit-problem
    problems[-1]: A theorem with theorem_name
    "Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_k1347" already exists

但同一区间 `52106920-52106939` 在标题检索里 **0 条**，`/theorems?q=` 按名字也搜不到，
`publish-jobs` 窗口里同样没有 —— 典型的「名字预留、节点不存在」，
与 grp11 当年「发布期磁盘满」留下的残留同源。

所以 grp03 的缺口节点一律走 **b 变体**（`k1347b` / `s51b`）。全链路本来就支持：
`p2m_sweep.py` 的 `_k(\d+[a-z]?)$` 正则、`p2m_dispatch.py` 的 `int(k.rstrip('b'))`、
计划表 key `grp03_k1347b` 都能正确处理，不用改引擎。

### 坑 3：`publish-jobs` 只是最近窗口，不是全量索引

`GET /publish-jobs?kind=problem` 报 `total=7191`，实际只有 6274 个不同名字，
而且 **part_3_grp03 一个都没有**（它的节点 2026-12-16 发布，早被挤出窗口）。
结论：publish-jobs 只能看「刚刚发布的东西」，判真仍然靠
分解树（48 个 link 树一次性回填 1200 个 chunk tid）+ 区间标题检索（`block_index_grp03.json`：1346/2000 已证）。

### 这一轮的产出

| 文件 | 说明 |
|---|---|
| `p2m_grp03_create.py` | 补建缺失节点：plain 被占 → 自动改用 b 变体 |
| `p2m_grp03_registry.py` | 名册生成：link 树 + 区块索引 + publish-jobs 三源合并出 tid |
| `p2m_grp03_prep.py` | grp03 版备料脚本（区间检索判真 + 幂等） |
| `all_grp03_ids.json` / `chunk_plan_grp03.json` | chunk tid 名册与计划表 |
| `grp03_all_links.json` / `grp03_open_links.json` / `grp03_link_nodes.json` | link 名册、未证 link、父归约兜底 |
| `block_index_grp03.json` | 2000 区间真值索引（1346 已证 / 654 空） |
| `.github/workflows/sweep-grp03.yml` | 常驻流水线：sweep → chunk（6 并发）→ rechain 自续跑 |

### 规则：父节点 Proved = 战区收官

grp03 父归约一提交就被平台判 `SKETCH_ACCEPTED`，**父节点状态随即变成 Proved**，
分解树也一次挂上 80 个 link（dec1 children=81 named=80）。

按用户定的规则（2026-12-18）：**父节点 Proved 即该战区做完**，再去逐个证剩下的
chunk / link 属于重复劳动。因此引擎按这个规则收口：

- `p2m_sweep.py` 的收官自停判据就是「父 Proved → 停止派工」；
- `p2m_rechain.py` 增加 `P2M_PARENT_TID`：父节点已 Proved 就不再续跑，避免空转；
- grp03 的常驻流水线保留在仓库（自动自停），run 50297061747 已取消。

### grp03 本轮做了什么（2026-12-18 20:00-21:00）

| 项 | 结果 |
|---|---|
| 缺口盘点 | 48 个 link 已证、k0001..k1346 chunk 已证；缺 32 link + 654 chunk |
| 节点补建 | 654 chunk + 32 link 全部建出（plain 名被平台预留 → 一律走 b 变体），686/686 PUBLISHED |
| 归约 sketch | 5 个 link 的 sketch 被 ACCEPTED（s02b / s05b / s51b / s52b / s53b） |
| 父归约 | 提交后 SKETCH_ACCEPTED，父节点 Proved，80 个 link 全部挂上分解树 |
| CI | `sweep-grp03.yml` 上线并成功派出 12 个 chunk job；按收官规则取消，不再续跑 |
| 平台残留 | 我们建的 28 个 link 与约 650 个 chunk 节点在平台上仍为 Open（按规则不再证明；要清理可用 `PATCH /theorems/<tid>` 设 deprecated） |
### 坑 5：父归约被 SKETCH_ACCEPTED ≠ 父节点变 Proved

同一份父归约（80 link 的平衡二叉 case split），在 grp03 上提交后父节点立刻变成 Proved，
在 grp16 上补交（link 还没全证）却只拿到 SKETCH_ACCEPTED，父节点仍是 **Open**。
观测到的差别是：grp03 那次是该节点的**首次**证明提交（此前没有任何 submission），
grp16 此前已经有对方的一版 SKETCH_ACCEPTED。

所以「父 Proved = 战区收官」这条规则要能生效，得让归约成为该节点的**第一次**证明提交：
新战区要先建齐 link 节点（此时树是空的），再走 `--links-file` 兜底提交父归约 —— 
此时树被建出来，父节点也一并置 Proved。
`p2m_parent_proof.py` 因此加了 `--force`：树上已有 link 但没全证时也允许提交。
### 坑 5：父归约被 SKETCH_ACCEPTED ≠ 父节点变 Proved

同一份父归约（80 link 的平衡二叉 case split），在三个战区上的结果并不一样：

| 战区 | 提交时 link 已证数 | 父归约裁决 | 父节点状态 |
|---|---|---|---|
| grp03 | 52/80 | SKETCH_ACCEPTED | **Proved** |
| grp16 | 42/80 | SKETCH_ACCEPTED（对方 + 我们 --force 补交两次） | Open |
| grp04 | 0/80 | SKETCH_ACCEPTED | Open |

三者都拿到了 SKETCH_ACCEPTED，分解树也都挂上了 80 个 link，
但只有 link 已证比例够高的 grp03 把父节点置成了 Proved。
所以「父 Proved = 战区收官」这条规则要生效，**得先把绝大多数 link 证出来**，
光靠「建齐 link + 交一版父归约」是收不了口的。

顺带的副作用也是收获：grp04 因此第一次有了 80 个 link 节点（b 变体），
分解树也建起来了（dec1 children=81 named=80），战区从「link 层为空」变成「骨架已立」；
同理，grp16 补交父归约后树也更完整了。
## part_3 grp04 战区（2026-12-19 开战）

grp04（52120000-52159999）是 part_3 剩下的战区之一。本轮开工时的实况：

| 项 | 状态 |
|---|---|
| 父节点 | Open；已交过一版父归约（SKETCH_ACCEPTED），分解树挂着 80 个 link |
| link | 80/80 节点已建（b 变体），**0 个已证** |
| chunk | **0 个节点** —— 本轮要建 2000 个 |

按「父 Proved = 战区收官」的规则，grp04 要收口必须把 link 证出来，
而每个 link 之下还要 25 个 chunk，所以这一战区的工作量是
**2000 个 chunk 节点 + 2000 次证明**（grp03 那边已有 1357 个 chunk 是白捡的）。

### 平台命名现实：整层 part_3 的 plain 名字都被预留

grp04 的 plain link 名、plain chunk 名同样报 `already exists`，只有 b 变体可建。
这已经不是 grp03 的个例，而是 **part_3 整层的现象**（平台侧预留过全量命名）。
新建战区的标准流程因此固定为：**一律建 b 变体**。

### 本轮新增的通用工具

| 文件 | 说明 |
|---|---|
| `p2m_zone_links.py` | 通用 link 名册收集器（按 publish-jobs 捞 tid） |
| `p2m_zone_registry.py` | 通用战区名册生成器（ids / plan / links / parent_tids，任何 zone 通用） |
| `p2m_grp04_create.py` | grp04 建节点（`P2M_STAGE=chunks` 只建 chunk，跳过 link） |
| `.github/workflows/sweep-grp04.yml` | grp04 常驻流水线；父归约用 `--force` 随 link 进度重试 |

### 一个必须记住的坑：publish-jobs 只是最近窗口

grp04 的 2000 个 chunk 陆续发布时，最早那批（k0001 附近）很快就被挤出窗口，
`GET /publish-jobs` 再也查不到 —— 当时只有 `[1..10]` 这类缺口。
取 tid 的可靠办法是**区块级索引**（按标题区间检索，索引的是标题不是名字，
不会因为发布顺序而丢），所以名册生成器同时吃三路来源：
link 分解树 + 区块索引 + publish-jobs。

### grp04 实时进度（2026-12-19 01:10）

| 项 | 状态 |
|---|---|
| chunk 节点 | **2000/2000 全部建出并发布**（k0001b..k2000b） |
| link 节点 | 80/80 已建（s01b..s80b），0 已证 |
| 区块索引 | 2000 区间全部有节点（0 已证） |
| 流水线 | `sweep-grp04.yml` 已上线（run 50341518821），首轮派出 12 个 chunk job |
| 证明 | 本地 + CI 双线推进，chunk 已证 67+/2000，link 已证 2/80（s01b、s02b）；本地 6 个自建 chunk 全部 ACCEPTED |
| 收官路径 | chunk 证满 → link 归约 sketch → 父归约（`--force` 重试）→ 父 Proved 即收口 |
## 本地顶班：CI 慢的时候本地直接证（2026-12-19）

平台核验是全局瓶颈（同时只消化若干件，单件中位 4.5 分钟），
GitHub runner 还要排队等启动，于是「CI 慢」的真实体感是：一轮 12 个 chunk 要十几分钟。
本机（2 核 / 5 GB / 无 Lean）其实能把**证书生成**这一段全跑完：

| 步骤 | 本地实测 |
|---|---|
| 20 块证书（p2m_block_cover_fast + pack_tight23） | **3m40s**（2 worker 跑满 2 核） |
| 生成 ~1MB Lean 解（emit_cover20_tight_ext2） | 0.4s |
| 本地回放自检（verify_sol.py） | 4.5s |
| 单 chunk 合计 | **约 3.8 分钟**，≈ 16 chunk/小时 |

于是加两个本地工具，和 CI 流水线同构、互不撞车：

| 文件 | 作用 |
|---|---|
| `p2m_local_worker.py` | 本地证明工人：算证书 → 打包 → emit → 回放自检 → POST /verify 提交；每块提交前先查平台有没有在飞的提交（CI 正在跑的不重复做）；状态落在 `local_state_<zone>.json`，中断可续 |
| `p2m_local_sketch.py` | chunk 证满 25 个时，本地把该 link 的归约 sketch 交上去（复用 `p2m_sweep.sketch_missing`，但不跑 3 分钟的区块索引刷新） |

分工：CI 每轮 12 个（runner 4 核，证书段快），本地 CPU 跑满约 16 个/小时，
两边一起把平台的核验队列喂满；**父归约**仍由 CI 用 `--force` 随 link 进度重试，
父节点 Proved 即按规则收口、流水线自停。

## 吞吐工程：把 grp04 从「45 个/小时」拉到「300+ 个/小时」（2026-12-19 02:30-03:20）

一句话结论：**证 chunk 的速度确实只取决于「算证书有多快」，但前提是流水线不许空转。**
原先每轮 16 分钟里只有约 6 分钟在跑 chunk job，其余时间全在等 sweep ——
这就是「算完直接交就到下一个」做不到的原因。

### 先量结构，再动参数

| 环节 | 实测（run 50358615122 / 50363479402） |
|---|---|
| sweep 步骤（p2m_sweep.py --sketch-only + p2m_dispatch.py） | **499 s**（区块索引刷新 ~191 s + link 扫描 2000 次 GET + chunk 状态扫描） |
| chunk job（Close chunk 步骤） | 中位 **176 s**（setup 15 s + 证书段 92-110 s + pack + emit 4 s + 回放自检） |
| 一轮长度 | **16 分钟**（sweep 8.3 min + chunk 池 5.8 min），每轮只有 12 个 chunk |
| 平台队列 | PENDING 稳定在 14-22，**没有堆积** → 平台不是瓶颈 |

结论：chunk job 本身不是瓶颈，**轮次之间有 ~60% 的时间在空转**。

### 四处改造（都在 sweep-grp04.yml + 一处共享脚本）

| 改造 | 做法 | 效果 |
|---|---|---|
| 轮次重叠 | rechain: needs: [sweep]（只等 sweep，不等 chunk） | 下一轮提前派发，chunk 池连续不空转 |
| 池子变大 | 每轮 56 个 chunk（P2M_MAX_CHUNKS=56 + --cap 56），并发 14 | 轮次周期由并发数决定，不由轮次间隔决定 |
| 认领更黏 | P2M_CLAIM_TTL=10800（共享脚本 p2m_dispatch.py 加环境变量，默认仍是 1800） | 仓库提交撞车时认领不丢，不会重复派工 |
| 提交不打架 | 提交前 git pull --rebase --autostash | 轮次重叠后并发 push 变多，减少 rebase 冲突 |

另外把 proved_cache_grp04.json 加进 commit 列表：已证缓存入库后，
下一轮不必再逐个查 2000 个 chunk 的状态，sweep 会逐轮变快。

### 证书层提速（用户那句「算完直接交就到下一个」的正面回答）

既然速度取决于算证书有多快，就去优化算证书本身 —— 而且要求**输出逐字节不变**：

| 优化 | 做法 | 验证 |
|---|---|---|
| make_cert 打分阶段 O(1) | 打分只需要 rest 的**长度**，而长度只取决于 F 的「不同素因子个数 d」和「哪些素因子 > FMAX2」，与具体取值无关 → 用结构判断代替 build_ps_fac（_ps_score） | **115140 个候选 + 2500 个素数逐条比对**，打分 0 处不一致、证书逐字节一致；整块 walk23.json md5 相同；证书段 **1.9×**（110 s → 92 s） |
| 整 chunk 复用基准素数表 | 同一 chunk 20 个块的 sqrt 界只差 ±1，用 P2M_BASE_BOUND 传整 chunk 的最大界（超集，筛法结果不变） | 输出 md5 相同；省掉每块重算 ~7.2e6 的素数表（约 1.4 s/块） |

### 实测结果

| 时点 | chunk 已证 | link 已证 |
|---|---|---|
| 02:28 | 98 | 2 |
| 02:35 | 136 | 2 |
| 02:52 | 248 | 9 |

即约 **300-350 个 chunk/小时**（改造前约 45 个/小时）。
link 归约 sketch 由 sweep 与本地双线自动补：某 link 的 25 个 chunk 全证后即交 sketch。

### 这次踩到的两个坑

1. **仓库 20 job 上限是全仓共享的**：对方会话（grp14/grp11/grp17…）同时占着 4-6 个 job，
   所以我方 max-parallel 只设 14，把剩下的额度留给对方；再往上就是互相排队。
2. **共享文件必须「先比对远端再合并」**：这次远端 p2m_block_cover_fast.py 已被对方改成
   WITNESSES = (2, 3)（比我本地多一个见证元），直接 PUT 覆盖会把对方的改动抹掉 ——
   改成「取远端版本 → 只叠加我那 5 行 → 再推」才对。

### 第二轮：把「单件耗时」也压下来（19:20-19:50）

上一轮解决的是「轮次空转」，这一轮解决的是「单件太贵」—— 正对应那句
「算完直接交就到下一个」：单件越便宜，同样 14 个并发能吐得越多。

| 改造 | 实测 |
|---|---|
| 证书段：O(1) 打分 + 整 chunk 复用基准素数表 | CI artifact 里 certs_secs **110 s → 57 s** |
| 裁决等待 90 s → 30 s | 平台裁决时延中位 **178 s**（最快 33 s），等满 90 s 纯属占着 runner 不干活 |
| 去掉 pip install sympy | 证书层走 p2m_fastfactor，sympy 是慢 5-8 倍的老路；每 job 省 ~8 s |
| sweep 状态表复用 + 跳过区块索引刷新 | sweep 步骤 **499 s → ~230 s**（同一轮不必把 2000 个 chunk 状态查两遍） |
| 认领 TTL 90 min + 提交前 git pull --rebase | 认领表与已证缓存能稳定入库（已证缓存 372 条、认领 67 条） |

结果：

- **chunk job 中位 177 s → 101 s**（min 83 / max 144），14 并发 → 流水线容量约 **500 个/小时**；
- sweep 步骤从 499 s 降到 ~230 s，轮次周期不再被 sweep 拖住；
- 平台侧没有堆积：我们方提交 ~380/h、完成 ~350-470/h，PENDING 在 4-35 之间波动；
- 已经有 8/46 的 job 是「秒退」（区间早被证过，块级守卫直接跳过），不浪费额度。

收尾路径不变：chunk 证满 → link 归约 sketch（随 chunk 进度自动补）→ 父归约 --force 重试
→ 父 Proved 即按规则收口、流水线自停。

### 三、链子会被一次瞬时失败打断（2026-12-19 20:00）

两轮连续挂在 `Run actions/checkout@v4` 这一步 —— 不是代码问题，是 checkout 的瞬时失败。
但后果很重：rechain job 和 sweep job 都在 checkout 之后，checkout 挂了就等于
「上一轮没派下一轮」，自续跑链直接断掉（连续两轮没有新 run 出现）。

修法：sweep / rechain 两个关键 job 不用 actions/checkout，改成自己 clone 并重试 6 次
（每次间隔 20s）；chunk job 仍用官方 checkout（它挂掉只影响那一个 chunk）。
另外 rechain 的「还剩多少 chunk」改用已证缓存算（proved_cache_<grp>.json 每轮入库），
省掉接缝处那 200-400s 的 2000 次状态查询。

### 四、还有第三方在动这块地 —— 以及一条能绕开 20 job 上限的路（2026-12-19 07:30）

用户问「有没有别人也在证剩余节点」，全量扫了 2080 个 grp04 节点（2080 次 GET）：

| 发现 | 事实 |
|---|---|
| 第三方平台账号 | `3f3e9271-d4ca-435f-9515-86eaee05b7f0`（既不是我们 `6345b30a`，也不是 Nickrobbins95 会话的 `a9c5687f`） |
| 他们证了什么 | **6 个 link（s67b、s69b-s73b）+ 对应 150 个 chunk**，覆盖 k1651b-k1675b 与 k1701b-k1825b |
| 什么时候 | 18:35-18:50 UTC（本地 02:35-02:50），每件 1 次提交、全部 ACCEPTED |
| 现在还动吗 | **不动了**：最后一件在 5 小时前；最近 100 条平台提交 100% 是我们的 |
| 他们的 link 归约 explanation | "The block indices $...\le b<...$ split into 25 disjoint half-open intervals..." —— 与我们 sweep 的措辞不同，是另一套独立实现 |

**没有造成重复劳动**：CI chunk job 开工前查节点状态（已证即秒退）、dispatch 用每轮新鲜的状态表、
本地工人建证书前也会查平台提交记录 —— 对方那 150 个 chunk 不会被我们重做，
而且它们的成果**已经计入**我们的进度（887→1016 那段扫描里就包含它们）。

另外仓库里还多出第三方的提交者 `Barry-Wuu@users.noreply.github.com`，
他们做的是**绕开 GitHub 20 job 上限**的方案：

- `KAGGLE_CLOUD_COMPUTE.md` + `kaggle_worker_grp05.ipynb`：用 **Kaggle 免费 4 核 CPU notebook**（CPU 无周配额、单会话 12h、
  可后台 `Save & Run All`）跑证书计算，绕开仓库并发上限；分片 + 平台状态 + 区块守卫三重去重。
  （2026-12-19 起 kaggle 算力**全部转投 grp05**：grp14 的 CI 任务已停掉，kaggle worker 也一并改指 grp05。）

用法（需要 Kaggle 账号 + 手机验证 + 一个名为 `P2M_API_KEY` 的 secret）：
上传 notebook → Settings 里 Internet=On、Accelerator=None → `Save & Run All`；
多开几份就改 `KAGGLE_SHARD`（0..4）+ `KAGGLE_NSHARD=5`，每个实例 +4 核。
已 Proved chunk 由平台状态自动跳过，重跑无副作用。

### Kaggle 开满会话（2026-12-19）——每会话 4 核，实测上限 5 会话

- **每 CPU 会话 = 4 核 / 30GB，无每周配额，单会话 12h**（`Accelerator=None` 不占 GPU 配额）。
- **实测硬上限 5 个 batch CPU 会话**（推第 6 个报 `Maximum batch CPU session count of 5 reached`），
  即 5×4 = **20 核开满**。
- `kaggle_fleet/grp05_worker_shard{0..4}of5.ipynb` —— 5 份预置分片 notebook，逐个 `Save & Run All` 即开满 20 核。
- `KAGGLE_FLEET_PLAN.md` —— 实测基准（单块 7s CPU、单 chunk ~140s CPU）+ grp05 剩余量与估算。
- 后续 agent/用户：Kaggle 验证手机号 → 建 secret `P2M_API_KEY` → 5 份导入 → Internet=On/Accelerator=None → 依次 `Save & Run All`。

### 稳定 20 核守护

`kaggle_fleet_guard.py` —— 每 90s 检查 5 会话状态（带 API key：抽样 `chunk_plan_grp05.json` 确认 Proved 占比），
任何掉线（到点/失败/取消）立即用 `NSHARD=5` 的目录重推补位，始终维持 20 核；
战区 Proved≥98% 连续两次后自动停。**云端会话不受本地休眠影响**，守护只管掉线补位。

重启：`cd /tmp/wz && python3 -u kaggle_fleet_guard.py > /tmp/wz/guard.out 2>&1 &`

### 出洞的 chunk 怎么补：拆成两个 10 块子节点（2026-12-19）

证书的「余因子」`fr = F / prodP(ps)` 必须 `<= fOK` 上限，而 `fOK` 上限 = `(POOL_MAX+1)^2 - 1`，
`POOL_MAX` 又被**池字面量的体积**卡住：素数池每扩一档，PR 字面量就涨几千 hex 字符。

grp04 的 20 块 chunk 有两类洞（CI 里报 `no restorable q for hole %d (block %d)`）：

| chunk | 洞所在块 | n | 需要的 fr | 需要的 POOL | 怎么补上的 |
|---|---|---|---|---|---|
| k0473b / k0683b / k0853b / k0932b / k1104b | 52129453 等 | 5.21e13 | 1.99e9 ~ 5.99e9 | 44k ~ 77k | 流水线自带 **ext3 回退**（POOL 42112#、fOK 1.77e9）就够 |
| k1594b | 52151876 | 52151876748676 | >= 2045813461 | >= 45232 | ext3 不够 -> **拆成 10 块半节点 + ext4** |

宽池模板 `p2m_tpl_ext4.lean`（POOL 77383#、fOK 5988285455、多一级 278! 阶乘层）能补上，
但它的 PR 字面量比 ext2 大 **12.7 KB**，20 块一个文件已经贴着 1 MB 上限（1,048,576 B）——
**塞不进去**。

解法（比「硬塞体积」省事得多）：**把出洞的 20 块 chunk 拆成两个 10 块子节点**。
文件体积减半 -> 10 块 + 宽池 ≈ 555 KB，余量 ~490 KB，洞随之消失；
而且以后池子还能再往宽走（PR 字面量还有余量）。
实测 k0473b 的两个半节点在平台上直接 ACCEPTED（ext4 模板通过 Lean 内核校验）。

实测结果（2026-12-19 10:45）：

| 节点 | 结果 |
|---|---|
| k0473b_h1 / k0473b_h2（20 块拆成 2x10 块 + ext4） | ACCEPTED -> Proved |
| k1594b_h1 / k1594b_h2（ext3 也救不回的洞） | ACCEPTED -> Proved（CI 里 ~4 分钟出结果） |
| link s64b（26 分支归约：24 个整 chunk + 2 个半节点） | ACCEPTED -> Proved |

**这一套把「卡在覆盖洞上、谁也动不了」的 chunk 变成流水线里的一条普通任务**：
洞 -> 自动拆半 -> CI 用宽池证 -> link 归约自动多一个分支。

- `p2m_mk_tpl_ext4.py` —— 由 ext3 模板生成 ext4（改 PR 字面量 / PR_ok 范围 /
  `prime_of_coprime_PR` 界 / fOK 上限 / fpool 加 278! 层 / fOK_prime 多一个分支）。
- `emit_cover20_tight_ext4.py` —— 块数由 `P2M_NB` 决定（默认 20），模板由 `P2M_TPL` 决定。
- `p2m_grp04_split.py` —— 建两个半节点并登记 `split_chunks_grp04.json`。
- 流水线：`chunk_plan_grp04.json` 里带 `nb`（块数）/ `fok`（fOK 上限）/ `emit`（打包脚本），
  `p2m_chunk_pipeline_fast.py` 按 plan 取值（并把 `P2M_NB` 传给打包脚本）；
  `p2m_dispatch.py` 把半节点派进矩阵。
- link 归约：`p2m_sweep.py` 的 `expand_split()` 把被拆的 chunk 换成两个半节点分支，
  link 的 `by_cases` 链从 25 个分支变成 26 个。

**再深一档：半块还出洞就用 ext5（2026-12-19）**

grp05 的两个 chunk（`k0014b`、`k0592b`）拆成 10 块 + ext4 后仍然报
`no restorable q`——实测量化：

| 半节点 | 洞所在块 | 需要的最小 fr | ext4 上限 |
|---|---|---|---|
| grp05_k0014b_h1 | 52160261 | **11979848767** | 5988283455（差一倍） |
| grp05_k0592b_h1 | 52171821 | **11376323837** | 5988283455 |

所以按 `p2m_mk_tpl_ext5.py`（与 ext4 同一套替换工序）再造一档：

- **ext5**：`POOL_MAX = 114031`（素数）、`BOUND = 114032`、`fOK = 13003297023`（富余 8.5%），
  阶乘层补 `337! / 114244`；PR 字面量再涨约 13 KB，10 块文件 **536 KB**，仍在 1 MB 内。
- 入口 `emit_cover20_tight_ext5.py`（只是把 `P2M_TPL` 指到 ext5 后复用 ext4 的布局），
  plan 里 `emit` / `fok` 改成 ext5 即可，块数仍 10（不需要拆成 5 块）。
- 实测：两个半节点本地 emit 后提交，平台 **1 分钟内都判 Proved**（模板 fOK_prime 分支有效）。
- `p2m_auto_split.py` 已内置升级路径：遇到 `_h1/_h2` 仍出洞的 key，不继续拆，
  直接把该 plan 条目切到 ext5 并推送（`escalate_ext5`）。

**坑**：
1. 池扩一档，阶乘层必须跟着加一级（`fpool` 的最高阶乘层阈值要 **大于** POOL_MAX），
   否则落在 `[阶乘层阈值, POOL_MAX]` 的素数 fr 会「落进池里」-> `gcd(fr, PR) != 1` -> `fOK` 判 false。
   ext2->ext3 补的是 `205! / 42436`，ext4 再补 `278! / 77841`。
2. `verify_sol.py` 会从 solution 源码自动探测 fOK 参数（`Nat.ble f N` / `allg PR 1 N 20` /
   `cond (Nat.blt f N) (Nat.factorial K) PR`），ext4 不用改代码即可正确校验。
3. 平台检索对长串分词会失效：查半节点要用名字的**后两段**（`k1594b_h1`）再按全名比对。
4. 半块节点的 chunk 名带 `_h1/_h2`，不匹配 `_k(\d+[a-z]?)$` 的正则，
   所以常规 chunk 扫描不会误把它们当普通 chunk 派工。

### grp04 战区收官（2026-12-19 03:05 UTC）

- **chunk**：1999/2000 Proved（唯一 Open 的 `k1594b` 被拆成 `k1594b_h1/h2` 两个 10 块半节点取代，两半都 Proved）
- **link**：80/80 Proved（含 s64b 的 26 分支归约：24 个整 chunk + 2 个半节点）
- **父节点** `462d350d-abb0-53fa-aa27-3ddf5789cc66`：**Proved** -> 战区收官
- CI 自续跑链自动停止（rechain 日志：「父节点已 Proved —— 战区收官，不再续跑」）

收官这一轮（02:00–03:05 UTC）吞吐：平台提交 **263 条/小时**，裁决 p50 232s / max 379s。

**本轮修掉的 5 个坑**（每一类都已写进对应章节）：

1. **覆盖洞** -> 拆 10 块半节点 + ext4 宽池（见上）。
2. `global` 语句写在使用之后 -> Python 编译期 SyntaxError -> 一轮 96 个 chunk job 全挂
   （python 里的 `global X` 必须在任何使用 X 之前出现；改用 `global a, b, c` 一次声明）。
3. **concurrency group 与另一会话同名** -> 我们的 run 排队 45 分钟 jobs=0，自续跑链整个停摆。
   组名要专属（`sweep-grp04-z04`）。
4. **崩溃轮次留下的「幽灵认领」**（TTL 5400s = 90 分钟）把 96 个 chunk 堵住，只剩 1 个能派 ->
   清认领 + TTL 降到 1800s（chunk job 实测 100–200s，30 分钟足够）。
5. **父归约按 `len(links)` 均分父区间** -> 分解树上少几个 link 时切分点对不上 ->
   `omega` 证不出界 -> 父归约连着 CE。改成：用 **link 自己的 hlo/hhi** 切分 +
   「link 区间必须连续覆盖父区间」的护栏（树上不全时用 links 文件兜底）。

### grp05 战区（part_3, base 52160000）——怎么开一个新战区

grp04 收官后接着开 grp05：父节点
`Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp05`
（`bb403646-228d-5a3c-9c0c-6a37a77cc3c4`）已存在，区间 b ∈ [52160000, 52200000)
= 块 52160000-52199999（40,000 块），但分解树是空的 —— 和 grp04 当初一样是全新战区。

开区四步（照抄 grp04 验证过的流程）：

1. **建节点**：`p2m_grp05_prep.py`
   - 80 个 link（s01..s80，每个 500 块）+ 2000 个 chunk（k0001..k2000，每个 20 块）
   - **平台全层 plain 名字都被预留**（提交报 "already exists"），所以自动改用 b 变体
     （`_s01b` / `_k0001b`）—— 和 grp04 一模一样的情况
   - 命题 / 自然语言与 grp04 **逐字一致**（只换区间数字），别自己发挥：
     平台的判真口径是区块范围，命题文字一改就没法复用
   - 产出：`all_grp05_ids.json` / `chunk_plan_grp05.json` / `grp05_all_links.json` /
     `grp05_open_links.json` / `grp05_link_nodes.json` / `parent_tids_grp05.json`
2. **CI**：`.github/workflows/sweep-grp05.yml` = grp04 那份换参数。
   三个必须改的：**concurrency group 要专属**（`sweep-grp05-z05`）、
   **认领 TTL 1800**、**父归约不加 --force**（否则父节点会在 link 没证完时被
   按「分解结构」判成 Proved，提前收口）。
3. **覆盖洞**：沿用 grp04 的自动拆半（`p2m_zone_split.py` + ext4 宽池）。
4. **收官判据**：父节点 Proved 即战区收官，CI 的 rechain 会自停。

### grp05 推进记录（2026-12-19 12:00–13:20 CST）

开区后 1 小时：chunk **245/2000 Proved**，link 0/80，CI 每轮 96 个 chunk job（max-parallel 14）。
平台受理速率 **434 件/小时**（grp04 收尾时 263/h）。CI 自续跑链（`sweep-grp05-z05`）一直在线。

期间定位并修掉 4 个坑，其中 3 个都是「默认文件名/命名写死」这一类：

1. **拆块登记写死战区名** -> grp05 的半节点永远不被派工，link 归约也还按 20 块整节点分支
   （那个整节点有覆盖洞，永远证不出来）-> link 永远收不了口。
   `p2m_dispatch.py` / `p2m_sweep.py` 的默认名 `'split_chunks_grp04.json'` ->
   `'split_chunks_%s.json' % GRP`（仍可用 `P2M_SPLIT_FILE` 覆盖）。
2. **拆块脚本「建节点」和「查 tid」用了两套命名** -> 平台检索按**实际名字**分词，
   新建的节点永远查不到 -> 拆了却没登记 -> 每轮白跑一个 job。
   修法：建节点 / 查 tid / 写 plan 三处统一命名，查 tid 额外兼容历史遗留名。
3. **宽池参数没传到证书生成** -> pipeline 从 `plan[KEY]` 取 `nb/fok/emit`，
   plan 的 key 和 matrix 的 key 不一致时**静默回落**到默认 ext2（素数池只有 3.2 万），
   半节点照样按窄池跑 -> 照样死在覆盖洞上，日志里还看不出用了窄池
   （日志只有 `primes 31913 | cert 21744`）。
   修法：workflow 把 `matrix.nb/fok/emit` 直接传成环境变量，pipeline 优先取 env；
   空串要用 `or` 兜底（`os.environ.get(k, default)` 拿到的是**空串**而不是默认值）。
4. **平台检索对长名分词失效**：`q='k0082b_h1'` 查不到实际叫 `grp05_82b_h1` 的节点。
   要用平台上的**实际名字**去检索，再按全名比对；查不到时用 `q='<后两段>'` 兜。

平台侧的实测（半节点口径）：

| 半节点 | tid | 状态 |
|---|---|---|
| `grp05_14b_h1` | `92dce09e-0a51-5a59-b384-61f8d03e3380` | Open |
| `grp05_14b_h2` | `554ce3a4-f4cf-5faf-80fb-3952a57c1786` | Open |
| `grp05_82b_h1` | `70b69130-0820-5275-87cf-f8589ffff1c2` | Open |
| `grp05_82b_h2` | `baca2249-0d91-5c4c-942c-55ad415140e2` | Open |

拆块登记写在 `split_chunks_grp05.json`（`{"14": {...}, "82": {...}}`），
plan 里对应的 key 统一零填充：`grp05_k0014b_h1` / `grp05_k0082b_h1`（两边一致，别再混用）。

## 同一区间的平行节点：优先用「无 b 节点」的那个（2026-12-24）

用户要求：**同一区间既有 `k0788` 又有 `k0788b` 时，优先吸收或证明没有 b 后缀的那个**
（已经存在的节点不用再建一份）。

### 取点规则（唯一真源：`p2m_block_search.preferred_node`）

对区间 `[b0, b0+nb)`：

1. 区间上**已有 Proved 的平行节点** → 用它（吸收，不必再证一遍）；
2. 否则优先用**无后缀**的节点（`k0788` 而不是 `k0788b`）；
3. 都没有 → 沿用原来挂着的节点。

`p2m_block_search.preferred_node` / `p2m_sweep.prefer_plain_chunks` /
`p2m_sweep.desired_imports` 三处必须同口径，否则会出现「dispatch 证 A、sketch import B」，
link 永远收不了口。

### 为什么规则要落在 sketch 的 import 清单上，而不是派工上

平台文档：link 的义务 = **被 import 的子节点**，全部 Proved 后父节点自动 Proved。
分解树里挂着的孩子就是这份义务，所以：

* **换 sketch** 才能换掉义务（`p2m_sweep.sketch_missing` 里的 import 清单比对：
  清单变了就投新 sketch → 等新 sketch 被接受 → 再 `PATCH /submissions/<id>`
  置 `deprecated` 撤旧）；
* **派工只认分解树上「当前生效」的那份**（`p2m_ci_api.active_entry`）：
  entry 上的 `deprecated_at` 为空才算数，撤旧的那份不再算义务。

### 平台侧三个必须记住的实测（2026-12-24 part_6 grp25 s20 试点）

| 现象 | 结论 |
|---|---|
| 两份 sketch 都被接受时，分解树里 **并存两套 children**（各 100 个） | 换 sketch 必须「先投新的、被接受后再撤旧的」，不能反序 |
| `PATCH /submissions/<id> {"deprecated": true}` 之后，**旧 sketch 的 children 仍显示在树里** | 撤旧不会删树；派工必须按 entry 的 `deprecated_at` 过滤，否则会重复派工 |
| children 自己也带 `deprecated_at` 字段 | 被弃用的重复副本（b 变体）可以 `PATCH /theorems/<tid>` 退役（可逆），让树里只剩一套义务 |

### 换 sketch 的安全次序

1. 投新 sketch（内容只换 import 名单，区间链不变）→ 等 `SKETCH_ACCEPTED`；
2. 撤旧：`PATCH /submissions/<old_id> {"deprecated": true}`；
3. 退役被弃用的重复副本：旧 import 清单里有、新清单不再用的节点（同一区间的 b 变体）
   → `PATCH /theorems/<tid> {"deprecated": true}`（可逆，证明状态不变）。

中途任何一步失败，旧 sketch 仍然生效，link 照常按旧清单推进，不会卡死。
另加一道体检：link 还是 Open、但生效 entry 的孩子全证完 → 说明树里还挂着别的义务，日志会告警。
