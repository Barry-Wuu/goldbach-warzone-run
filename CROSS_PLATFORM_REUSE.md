# 跨平台复用分析：goldbach.tech ↔ Prove2Me

> 结论先行：**重复劳动确实存在，但不在"同一段数被证两遍"的意义上**；
> 两边做的是同一类交付物（分块见证证书），却覆盖几乎不重叠的数值区间。
> **证书文件不能直接搬运**（工具链钉版、静态守卫、验收流水线是硬约束；
命题层经实测已从"根本性障碍"降级为"换一层外壳"——定义根是公开的）；
> **证书载荷（纯数据）可以搬，而且那才是有价值、可审计的部分。**

本文所有断言均以本次实测为依据：Prove2Me 侧数据来自 `prove2.me/api/v1`，
goldbach.tech 侧数据来自 `HELPMEEADICE/goldbach-proofs`（Apache-2.0）主分支
与 `https://www.goldbach.tech/verified-imports.json` 的公开说明。

---

## 1. 两边到底在证什么

| 维度 | Prove2Me（Richstein2001 任务） | goldbach.tech（研究台） |
| --- | --- | --- |
| 目标命题 | ∀ 偶数 n ≤ 4×10^14，∃ 素数 p,q，n = p + q | `StrongGoldbach`：∀ 偶数 n ≥ 4，∃ 素数 p,q，n = p + q（**完整猜想**） |
| 命题写法 | `∃ p ∈ (Icc 2 5569).filter Nat.Prime, ∃ q ∈ GoldbachSieve.survivors … 20000000, n = p + q` | `∀ n, 4 ≤ n → Even n → ∃ p q, Nat.Prime p ∧ Nat.Prime q ∧ p + q = n` |
| 路线 | Richstein 2001 分段筛 + Pocklington 素性证书（**纯有限计算**） | GRH（Dirichlet）+ 圆法/解析估计 + Buchstab 切换；小偶数支线 RFC1 |
| 有限段的量词 | 逐块（10^6 个整数一块）全覆盖，共 4×10^8 块 | `chen_4e18_to_1e25000_pure_grh`：∀ 偶数 N ∈ [4×10^18, 10^25000]，∃ 素数 p，N = p + m，Ω(m) ≤ 2（**纯 GRH 下的 1+2**） |
| 目标主体规模 | 单块证书 ~1.0 MB 文本 × 2×10^7 块 ≈ 2×10^13 B | `lean/Conjectures/Goldbach` 解析模块 1154 个；`Conjectures/Cuts` 证书模块 4124 个；`Migrated/Visio-Vanitas` 7418 个（Our Proof 的 k2 已并入） |

**关键差异一：区间接壤而非重叠。**
Prove2Me 的 Richstein 任务止于 4×10^14（每条 chunk 命题都写死 `b < 400000001`）；
goldbach.tech 自证的有限段从 4×10^18 起。中间那 4 个数量级的带
[4×10^14, 4×10^18]：

* 我们没爬到（grp17 只到 ~5.27×10^13，grp19 收尾也只到 5.28×10^13）；
* 他们**没有 Lean 证书**，RFC1 明确写：4 ≤ n ≤ 4×10^18 由 Oliveira e Silva–Herzog–Pardi
  的已发表计算覆盖，"数学论证可引用该结果"，但
  **"若交付 Lean 定理，要有能在项目中核验的同范围证明或计算证书"**。

也就是说：**两边从两头朝同一个洞走，谁都没把洞填上。**

**关键差异二：交付物同构，引擎不同。**
goldbach.tech 的 RFC1 把"有限见证或分块证书"列为可接受的交付方式，原文：

> 给出已证明包含全部待查数的区间或剩余类。每个置位的偶数须对应一个 p、一个 q、
> 二者的素性证明及 p + q = n。用各个见证集合的并覆盖整块，核对首尾偶数。
> 若有剩余，把剩余集合及其完整性证明交给下一组。

这与我们的 chunk 证书**逐条同构**：位掩码 + 见证对 + 素性证明 + 覆盖 + 余量交接。
但底层机器完全不同：他们用 `SwitchGroupCert / FamilyWitness / WitRunTree / DpRowTab`
组成的结构化见证树（264 个 rounded 证书分片，单片 526 KB），靠自建的
`CoarseSieveSoundness / CoarseHeadSoundness / …` 声���框架回收；
我们用扁平的 Pocklington 记录 + 覆盖游走，靠 `decide` + 内核归约回收。

模块名扫描也印证了这一点：对方仓库里 `Pocklington` 0 处、`Richstein` 0 处、
`Segmented` 0 处、`Survivor` 1 处（还是解析对象 FareyTerminalSurvivors）。
**同一套分块证书被两套形式化各实现了一遍。**

---

## 2. 重复劳动发生在哪里

### 2.1 已经发生的重复：证书生成器本身

这类分块证书是**规范化算法**的产物：给定块区间和打包方案，输出字节是确定的。
实测证据：grp21 父节点那份被平台 ACCEPTED 的归约证明（Nickrobbins95 提交，
submission `2e2dd389-…`），我们的生成器 `p2m_parent_proof.py` 独立产出的版本
与它**逐字节一致**。换句话说，两支队伍在同一个归约问题上交了同一份字节，
平台两份都收了。这说明重复的代价可以低到"零新增信息"，但**时间是实打实花掉的**。

### 2.2 潜在但尚未发生的重复：把有限证书算两遍

只要 Prove2Me 继续往 4×10^14 爬、goldbach.tech 继续做 RFC1 的小偶数带，
两边的"分块见证证书"产线会在 [4×10^14, 4×10^18] 上正面相撞。
届时真正该做的不是各算一遍，而是**交换证书载荷**（见第 4 节）。

### 2.3 不构成重复的部分

* 他们的解析路线（1154 个模块）与我们的有限计算路线没有交集；
* Our Proof 的 `1+2` 命题（N = p + m，Ω(m) ≤ 2）与我们�� N = p + q 两素数**不是同一个命题**，
  它的证书不能替代我们的；
* GRH 前提下的 10^25000 量级区间，无人做、也不需要我们做。

---

## 3. 为什么证书文件不能直接搬（四道硬约束）

以下每条都有实测或源码依据，不是推测。

### 3.1 命题层：定义根其实是公开的，缺的只是一个 import 白名单名额

我们的 chunk 命题写成 `q ∈ GoldbachSieve.survivors …`。实测结论：**定义根不是平台私有的**
—— `GET /definitions/66ac4c11-f6e1-4e3a-91b6-4c831dbf2cfb` 直接返回完整 Lean 源码：

`@lean
def survivors (lo hi cutoff : ℕ) : Finset ℕ :=
  let primes := (Finset.Icc 2 cutoff).filter Nat.Prime
  (Finset.Icc (max 2 lo) hi).filter fun q =>
    (primes.filter (fun r => r ∣ q ∧ r ≠ q)).card = 0
`@

我们已把它逐字节 vendored 到 `Definitions/Def_GoldbachSieve.lean`（sha256 `6f63d2bc…`，
见 `definition_root.json`），并写进证据清单的 `defs` 数组
—— **这与 goldbach.tech 的 `defs` 语义（定义根里每个模块的源文件哈希）完全对齐**。

更关键的是这段定义让我们看清了命题的真正形状。`survivors(lo,hi,R)` =
「[max 2 lo, hi] 中不被任何 ≤R 的素数整除（筛除素数自身除外）的数」。
而我们的 cutoff 恒为 2×10^7 = √(4×10^14)：

* 若 q 是合数，其最小素因子 r ≤ √q ≤ 2×10^7 = R，且 r ∣ q、r ≠ q → q **不是**存活数；
* 若 q 是素数，≤R 的素数中只有 q 自身整除它，而定义显式保留筛除素数自身 → q **是**存活数。

所以在 4×10^14 以内，**`survivors(lo,hi,2×10^7)` 恰好等于区间内的素数集**。
也就是说我们的 chunk 命题字面上就是逐块的 `StrongGoldbach`
（n = p + q，p 素数且 p ≤ 5569，q 素数）。

因此搬运到对方仓库不是「换一套数学对象」，而是**换一层外壳**：
把上面那段定义内联进同一个 .lean 文件（只需删掉 `set_option autoImplicit false`
这一行——它不在对方放行的 set_option 形式里），把 q 的成员条件改写成 `Nat.Prime q`
（或保留存活数写法并补一条 `survivors → Nat.Prime` 引理），再按第 3.4 节走他们的核验。
对方的 import 白名单不再是障碍：定义变成同文件里的 `def`，不产生任何 import。

另一件常被忽略的事：**我们的证书载荷本身已经独立证明了 q 是素数**。

### 3.2 工具链钉版：Mathlib 提交不同

| | Lean | Mathlib |
| --- | --- | --- |
| Prove2Me | 平台固定 | `mathlib_rev = 0df444a360eaa60ab8c11dca51a86af692955474` |
| goldbach.tech | 4.36.0（编译器 `611c117b…`） | `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` |

我们的证书核心是 `decide` + 内核归约，对 `Finset` / `Nat.Prime` 的**定义展开**敏感。
换 Mathlib 版本不保证同一份字节还能过内核，所以"搬运"在他们那边等于"**重新验证**"，
而不是"复制即用"。他们的 KProof 导出还要求本机 Lean 恰好是 4.36.0 且有锁定 Mathlib 缓存。

### 3.3 静态守卫：实测命中项

本仓库把对方的 `tools/goldbach.py`（Apache-2.0）守卫规则逐条移植到
`p2m_goldbach_guard.py`，对我们自己的产物跑体检，结果见
`goldbach_guard_report.md`：

| 命中类别 | 次数（7 个文件） | 说明 |
| --- | ---: | --- |
| `import_not_allowed` | 167 | 其中 162 条是父节点证明的 80 个 `Theorems.Thm_*` 导入 + 5 个 chunk 证书各 1 条 `Definitions.Def_GoldbachSieve` |
| `forbidden_token` | 9 | 5 个 `set_option`（`autoImplicit false` / 裸 `maxHeartbeats` / 裸 `maxRecDepth`） |

**可机械修好的部分：**

* `set_option`：对方只放行带 `in` 的作用域形式
  （`set_option maxRecDepth N in`），我们三行都是裸形式 → 加 `in` 即可；
* `%`：对方正则只拦相邻写法 `[A-Za-z0-9_]%`，而我们的证书写的是
  `x % 256`（带空格）**不命中**，且热路径本来就用 `Nat.mod` → 无需改动。

**不可机械修好的部分：**

* `Definitions.Def_GoldbachSieve` 必须在对方仓库本地重建（第 3.1 节）；
* **父节点归约证明直接出局**：它 import 80 个 Theorems 模块，触发 81 条 import 拒绝，
  且远超对方"社区模块直接+间接依赖 ≤ 16 个"的预算。**归约证明只能重写，不能搬。**

其它项均合规：单文件 1,012,746 B < 对方 2 MiB 上限（注意 Prove2Me 自己只有 1 MiB，
我们的产物卡在两边的下限之间）；无 `sorry` / `native_decide` / `bv_decide` /
`axiom` / `admit`；公理闭包与对方要求（propext、Classical.choice、Quot.sound）兼容。

### 3.4 验收流水线：他们要的是"已验真模块"，不是"一个文件"

对方的判定单元是**模块**而不是文件：提交者本地导出 KProof → 服务端净室复核
（源码编译 ≤ 30 min、独立内核复核 ≤ 20 min、16 GiB、最多 4 路、沙箱禁网）。
只有通过后才以原作者身份 commit 到 `main`，并进入**受信模块索引**
`https://www.goldbach.tech/verified-imports.json`（扁平 JSON，键=模块全名，值=64 位小写 sha-256）。
静态守卫还规定：绕过 CLI 上传含 `sorryAx` / 非法公理 / 畸形 KProof / 源码调包，**一击永久封号**。

所以单个 chunk 证书（约 1 MB、20 段 `decide`+内核）逐个送审**有可能**过；
**批量搬运 400 个必然超预算**——他们的阶段 2 是逐模块编译的。

---

## 4. 能搬什么 / 不能搬什么

| 资产 | 可否跨平台搬运 | 说明 |
| --- | --- | --- |
| Lean 证书**文件**（chunk） | ❌ 原样不行；改写后可 | 定义根可内联（已 vendored）、改 `set_option`、换 Mathlib 重验、走 KProof + 净室复核 |
| **定义根** `GoldbachSieve` | ✅ | 平台公开源码，已 vendored（sha256 `6f63d2bc…`），可内联进对方文件 |
| 父节点**归约证明** | ❌ | 80 个模块导入、81 条守卫拒绝、超 16 依赖预算 |
| **证书载荷**（Pocklington 记录 (a, R, f_i^{e_i})、覆盖位掩码、块边界） | ✅ **这才是可搬的** | 纯数据，与证明器无关；记录自带素性证明，对方用 `Nat.Prime` 重述即可，**连 `survivors` 翻译层都不需要** |
| **已证结论**（"块 X 的每个偶数都是两素数之和"） | ✅ 以**数据**形式 | 需要一个可复核的重述层，而不是一个可 import 的模块 |
| 证据清单（rests_on / defs 的 sha256） | ✅ 形态可直接借鉴 | 对方检查器通过时打印 `MANIFEST {"rests_on":[{"module","sha256"}…],"defs":[…]}` |
| 受信模块索引（module → sha256） | ✅ 形态完全同形 | 本仓库已实现 `verified_modules.json`，与对方 URL 同格式 |

**一句话**：*证明文件不可搬，证书数据可搬；不可搬的部分要靠"重建 + 重验"，
可搬的部分要靠"清单 + 索引"来保证搬过去的东西和这边验过的是同一份字节。*

---

## 5. 本仓库为此新增的东西（已落地）

| 文件 | 作用 |
| --- | --- |
| `p2m_manifest.py` | 生成证据清单 `evidence_manifest.json` 与受信模块索引 `verified_modules.json`；记录每个产物在平台上的 theorem_id / submission_id / status |
| `p2m_manifest_check.py` | CI 门禁：哈希一致、无 `sorry`/`native_decide`、无凭据泄漏、登记状态必须是 ACCEPTED、索引只收录已验真产物 |
| `p2m_goldbach_guard.py` | 把 goldbach.tech 的静态守卫原样移植到本地，对我们的产物做"可搬运性体检"，输出 `goldbach_guard_report.md` |
| `p2m_config.json` | 钉住平台 mathlib_rev、文件上限、战区坐标，以及对方的工具链与限额（便于日后对接） |
| `evidence_registry.json` | 产物 → 平台证明身份 的登记表（`p2m_manifest.py record` 增量写入） |

**为什么这四件是搬运的前置条件**：没有 sha256 钉版，第三方无法判断
"我手上这份证书和贵方当初验过的是不是同一份字节"；没有 manifest，
没人能判断结论依赖的模块有没有被换掉。这两样齐了，
跨平台复用才是可审计的，而不是靠信任。

---

## 6. 若真要把一个 chunk 证书送进 goldbach.tech：改写清单

1. 把 `Definitions/Def_GoldbachSieve.lean` 的定义**内联**进同一个 .lean 文件
   （删掉 `set_option autoImplicit false` 那一行），避免触发对方的 import 白名单；
2. 把命题从"q 是存活数"改写成 `Nat.Prime q`（落到 `StrongGoldbach` 的形状），
   或补一条 `survivors → Nat.Prime` 引理（依赖 √(4×10^14) = 2×10^7）；
2. 把命题从"q 是存活数"改写成 `Nat.Prime q`（落到 `StrongGoldbach` 的形状），
   或补一条桥接引理后直接复用；
3. 三行 `set_option` 改成 `… in` 作用域形式；
4. 确认 import 只剩 Mathlib / Main / Statements / Lib.* / New.*（4 个 Mathlib 导入已合规）；
5. 在 Lean 4.36.0 + Mathlib `fc4f59e5…` 下重新编译，导出 KProof；
6. 走 `python tools/goldbach.py submit` 的净室复核（源码编译 ≤ 30 min、
   内核复核 ≤ 20 min、16 GiB）；
7. 通过后模块进入受信模块索引，别人才能 import。

工作量评估：**单个 chunk 是"半天量级的改写 + 一次核验"；400 个 chunk 的批量搬运
不现实**（净室编译是逐模块的）。真正划算的做法是第 4 节的"搬数据"：
把 Pocklington 记录与覆盖掩码交给对方，用他们自己的 `Nat.Prime` 框架重做检查。

---

## 7. goldbach.tech 在 4×10^14 以下到底做了什么：答案是「什么都没做」

这是本次调研最关键的一条，四条独立证据：

1. **RFC1 原文把整段扣除**：「$4\le n\le C$」由 Oliveira e Silva–Herzog–Pardi 的已发表计算覆盖，
   「数学论证可引用该结果」；首轮范围写的是「$4\le n<X(5)$。**扣除文献覆盖后**只涉及编号 75 至 99 的
   25 带，第 75 带只取后段」——即 $[4, C]$ 被**整段从 Lean 工作里扣掉**。
2. **冻结任务目录里没有这一段**：`research/gaps.json`（1,222 条任务）出现的数值下界只有
   $4\cdot10^{18}$（31 处）、$7\cdot10^{43}$、$10^8$、$10^{44}$；
   **$10^{14}$ 出现 0 次**。
3. **他们唯一的有限证书程序从 $C$ 起步**：`research/checkpoint/verify_rfc1_batch2.py` 的首点是
   $C+2 = 211 + 3999999999999999791$，$C = 4\cdot10^{18}$。
4. **带「小范围」字样的文件量级极小**：`lean/Archive/Goldbach/FiniteRough58To316` 与
   `FiniteRough229To1303` 是 $\Omega$ 上界辅助引理，区间只有几百到一千。

**结论：在 $[4, 4\times10^{14}]$ 这一段，Prove2Me 的分块证书是唯一的机验产物；
goldbach.tech 只有一句文献引用。** 两边在低区**不是重复劳动**，
而是「一方全量机验、一方引用文献」——分工是互补的。

## 8. 但框架已经对上了：他们的有限证书机器和我们一一对应

| 组件 | goldbach.tech | 我们 |
| --- | --- | --- |
| 覆盖引理 | `FiniteWitnessTranslateBitset`：$D \subseteq P.\mathrm{biUnion}(\mathrm{fun}\ p \Rightarrow Q.\mathrm{image}(\mathrm{fun}\ q \Rightarrow p+q)) \Rightarrow \forall n \in D,\ \exists p q,\ \mathrm{Prime}\ p \wedge \mathrm{Prime}\ q \wedge p+q=n$ | 覆盖游走（同一语义） |
| 例外处理 | `FiniteExceptionWitnessCover`：二阶矩 $< b^2$ ⇒ 全覆盖 | 余量交给下一组 |
| 位打包 | `Archive/…/FiniteRough58To316`（1.25 MB）：位切片分层轮 + 全加器合并 | 39+19 bit 紧凑布局 + 内核回放 |
| 素性证书 | `LUCAS[n] = (见证底数, n−1 的全部不同素因子)` | Pocklington 记录 `(a, F, R, ps, fr)` |

**搬运因此不是「把 Lean 文件塞过去」，而是「把数据喂进他们已经写好的框架」。**

## 9. 我们已经把载荷翻译成他们的 schema：`p2m_export_lucas.py`

我们的 Pocklington 记录满足 $q-1 = F \cdot R$，$F = (\prod f_i^{e_i})\cdot fr$（$fr$ 为素数），
$F > \sqrt q$；他们的 `LUCAS` 条目要的是「底数 + $q-1$ 的完整素因子分解」。
导出器把两者对齐（把余因子 $R < 2^{23}$ 试除分解）。

实测（3 个块，10,898 条见证）：

* `fr` 100% 确认为素数；
* `R` 100% 试除分解成功，**没有一条不完整分解**；
* 每条记录都满足 $\prod \mathrm{factors} = q-1$ 且 $F > \sqrt q$。

即：**我们的载荷与他们的见证表是同一种东西，1:1 可互译。**
剩下的只有「换 Mathlib 版本重验 + 改写外壳 + 过他们的 KProof/净室核验」这三步工程活。
