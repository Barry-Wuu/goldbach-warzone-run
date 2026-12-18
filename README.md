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

## 别只等 CI：本地也能跑 chunk（任何 agent / 会话都可以）

GitHub Actions 只是执行器之一：账号同时能跑的 job 数有限（经常一堆 run 在排队等 runner），
而平台 `/verify` 队列才是最终瓶颈。所以看到本仓库的 agent 不必等 fleet 串行发 workflow——
只要拿到 `P2M_API_KEY`，直接在本机跑同一份 pipeline，和 CI 并行抢平台验证队列：

```bash
cd <repo>
export P2M_API_KEY=p2m_...                   # 与仓库 secret 同一个 key
python3 p2m_chunk_pipeline_sNN.py <chunk>    # 例: python3 p2m_chunk_pipeline_s63.py 1586
```

- **前提**：该 link 的 `chunk_nodes_sNN.json` + `p2m_chunk_pipeline_sNN.py` 已在仓库（sNN 的 workflow 已入仓库），
  chunk 节点已建立（`/theorems?q=grp23_k<chunk>` 可查），且该 link 的 sketch 已 `SKETCH_ACCEPTED`。
- **依赖**：Python 3 + `numpy` + `sympy`（`p2m_fastfactor.py` 运行期会替换 sympy 的 isprime/factorint）。
- **资源**：单个 chunk 的证书阶段 4 线程吃满 4 核约 40s（emit ~4s，solution ~1015 KB），之后全是等平台 `/verify`。
  等待验证时不占 CPU，**单机建议同时跑 2–4 个 chunk 进程**；再多也不会更快（平台验证并发 ~5）。
- **状态**：state 落在 `state/sNNc<chunk>.json`，块证书缓存在 `p2m_block_<B>_walk23.json`，可断点续跑；
  节点已 `Proved` 的 chunk 会被 stage 0 直接跳过。
- **别和 CI 打架**：本地开跑的 link，就让 fleet 不要再 dispatch 同一 link（或反过来），
  否则两边会给同一个 chunk 各提一份 solution，白烧平台验证配额。
- 本地 state 是临时的：提交 `ACCEPTED` 后平台节点就会变 Proved，其他执行器（CI）自动跳过，无需回传。

## 战区现状

| 战区 | 区块 | 状态 |
|---|---|---|
| s41 | 52900000–52900499 | ✅ Proved |
| s48 | 52903500–52903999 | ✅ Proved |
| s51 | 52905000–52905499 | ✅ Proved |
| grp20 s31–s42, s44, s46, s66–s69 | 52760000–52799999 子段 | ✅ Proved（2026-12-18） |
| grp20 s30, s43, s45, s47–s65, s70–s80 | 同上 | 🚧 收尾中 |

### grp20（52760000–52799999，80 个战区）

grp20 的 chunk 命名是 `..._part_3_grp20_kNNNN`，第 s 个战区 = k 编号
`(s-1)*25+1 .. s*25`，第 k 个 chunk 的起始块 `b0 = 52760000 + (k-1)*20`。
通用 pipeline `p2m_chunk_pipeline_gen.py` + `chunk_plan.json` 已支持 grp20，
`chunks-grp20.yml` 接受 `chunks` 输入（plan key 的 JSON 数组），建议每批 150 个。

## 优化与整合

加速实现、实测数据、plan 隔离约定、战法要点，统一见 **[OPTIMIZATIONS.md](OPTIMIZATIONS.md)**
（原 `OPTIMIZATIONS_grp17.md` / `OPTIMIZATIONS_grp23.md` 已合并进去）。

要点：`p2m_fastfactor.py` + `p2m_gen_fast.py` + `p2m_block_cover_fast.py`
（产物逐字节一致），`p2m_chunk_pipeline_fast.py` 做 4 路并行，证书阶段 ~5.8×；
grp20 走 `chunks-grp20.yml` + `chunk_plan.json`。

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

## grp17 战区提速改造（快分解 + 并行 + 回放校验）

见 [OPTIMIZATIONS_grp17.md](OPTIMIZATIONS_grp17.md)：
- `p2m_fastfactor.py`：纯 Python 素性/因子分解，替代 sympy，证书阶段 4.3x 提速
- `p2m_chunk_pipeline_fast.py`：20 块并行 + 快分解
- `verify_sol.py`：独立回放校验器（掩码覆盖/证书阶条件/finOK）
- `chunk_plan_grp17.json`：本战区计划表（别用 chunk_plan.json，会与 grp20 撞名）
