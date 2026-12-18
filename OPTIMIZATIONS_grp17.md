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

---

## 二期：自转调度器（2026-12-18 上午）

第一期把「单个 chunk 的生成」提速 4.3 倍，但整条流水线还是「人投 CI、人盯平台」。
二期把调度搬进 CI，让战区脱离会话自转。

### 新增文件

| 文件 | 作用 |
|---|---|
| `p2m_dispatch.py` | **调度器**：算出「现在该做哪些 chunk」，输出动态矩阵 |
| `.github/workflows/sweep-grp17.yml` | cron 每 3 分钟自跑；prepare 出矩阵，chunk 矩阵并行执行 |
| `open_links_grp17.json` | 36 个 link 的 theorem_id（调度器用来补 sketch / 查状态） |

### 调度器怎么算待办

1. **状态不逐个查平台**：900 个 chunk 的状态从 **36 个 link 的 decomposition** 一次拿到
   （36 次请求覆盖 600 个子节点，缺的再单独补查），省掉 800+ 次 API 调用。
2. **在飞数**：从平台最近提交列表统计「我的 chunk 里 PENDING 的个数」。
3. **待办 = Open 且无在飞提交 且历史失败次数 < 3**，数量受 `--cap 16` 限制（按在飞数动态放行）。
4. 输出 `plan_run.json = {matrix: [{key, tid, b0}], plan: {...}}`，
   workflow 用 `matrix.include` 把 tid/b0 注入每个 job（不需要共享 artifact）。

### pipeline 的三处进化

| 进化 | 说明 |
|---|---|
| **投递前自检** | emit 后先跑 `verify_sol.py` 本地全量重放（掩码覆盖 / 证书阶条件 / 终态 / finOK），不通过就**不投递**，不浪费平台验证额度 |
| **NOWAIT 早退** | 投递后只短轮询 150 秒；没出结果就直接结束 job，把 GitHub runner 立刻释放（平台侧照常验证）。仓库并发上限只有 20 个 job，早退能让同一份 runner 额度服务 5 倍以上的 chunk |
| **瞬时错误重试** | 平台返回 ERROR / FAILED（排队超时等）时自动换 submission id 重投，最多 3 次；CE / SORRY 则直接失败（那是证明本身有问题，不能重投） |

### 自转能力

* cron 每 3 分钟跑一次 sweep：自动补 link 的 sketch（chunk 发布齐了才补）、
  自动挑待办 chunk、自动把刷新后的 id / 计划表 commit 回仓库。
* `concurrency: group: sweep-grp17 / cancel-in-progress: true` 防止 sweep 堆积。
* sweep 失败不影响 chunk 流水线；chunk 失败会被下一次 sweep 重新拾取（失败 3 次才放弃）。

### 新增坑位

7. **仓库并发上限是公共的**：整个仓库同时最多 20 个 job 在跑（两个会话共用）。
   对方有 5 个 warzone workflow 在跑时，我的 job 会大量排队 —— 这不是我的 job 慢，
   是 runner 不够。想提速只能让 job 跑得更短（NOWAIT），不能指望加机器。
8. **workflow 的表达式别手拼**：用 Python 生成器统一拼（`mk_sweep_workflow.py`），
   手写很容易多写/少写一个括号，症状是 CI 里文件名变成 `p2m_chunk_pipeline_fast}.py`。
9. **cron 在公共仓库上会被延迟**：计划任务实际触发时间可能晚十几分钟，
   所以「手动 dispatch + 静态矩阵」仍然要保留，两条腿并行。
10. **env 里别塞 shell 默认值**：写成 `MAX_CHUNKS: ${ inputs.max_chunks }}` 会被当成字面量
    "12:-60"，应该只放表达式，默认值放到命令行参数里。
---

## 三期：ext3 证书格式 —— 补上「q-1 含大素因子」的覆盖洞（2026-12-18 晚）

grp17 收官阶段只剩一个 chunk（k1869，blocks 52677360-52677379）证不出来，
CI 报的错是：

```
RuntimeError: p2m_block_cover_fast.py 52677379 exit=1
RuntimeError: no restorable q for hole 174336 (block 52677379)
```

### 根因

块覆盖算法给每个偶数 n 找见证 q = n - p（p 为 <= 5569 的素数），
q 必须带一份 **Pocklington 证书**才能进走法。ext2 框架里：

* `fOK` 上限 = 1350048048 = 36743^2 - 1，素数池 `PR` 覆盖 <= 36742；
* 证书结构 `F = prodP(ps) * fr`，`fr` 是 `F` 里剩下的大素因子；
* `ps` 的 f 只有 **15 bit**（<= 32767），装不下大素数。

于是 **q-1 里 > 1.35e9 的素因子只能当 `fr`**，而 `fr` 又被 `fOK` 卡在 1.35e9 以下 ——
这类 q 根本拿不到证书。

block 52677379 的洞 n = 52677379348672 有 **12 个** 候选 q（p <= 5569 的素数），
逐个拆 `q-1` 后全部含超限素因子：

| p | q-1 的分解 | 卡住的素因子 |
|---|---|---|
| 593 | 2 · 593 · 44416002823 | 4.4e10 |
| 1223 | 2^3 · 6584672418431 | 6.6e12 |
| 1571 | 2^2 · 5^2 · 526773793471 | 5.3e11 |
| 2939 | 2^2 · 53 · 248478204461 | 2.5e11 |
| 3209 | 2 · 26338689672731 | 2.6e13 |
| 3413 | 2 · 26338689672629 | 2.6e13 |
| 3911 | 2^3 · 5 · 41 · 32120353259 | 3.2e10 |
| 3923 | 2^2 · 23 · 572580210269 | 5.7e11 |
| 4889 | 2 · 23 · 1145160420517 | 1.1e12 |
| 5081 | 2 · 5 · 1579 · **3336122821** | 3.3e9 |
| 5261 | 2 · 5 · 5267737934341 | 5.3e12 |
| 5399 | 2^3 · 47 · 79 · **1773410293** | 1.77e9 |

注意最后两个：只要 `fr` 上限超过 **1.773e9**，就有 q 可以出证书。

### 修法：ext3 模板

`fr` **不参与打包**（`certOK` 里 `fr = F / prodP(ps)` 是现算的），
所以放宽 `fr` 上限**不需要改任何位布局**，只需改模板的三处数字：

1. 素数池 `PR` 从「<= 36742 的素数乘积」扩到「<= 42112」——
   `PR` 字面量只涨 **1939 字节**（13174 → 15113 个 hex 字符）；
2. `fOK` 上限 `1350048048` → `1773504768`（= 42113^2 - 1）；
3. `prime_of_coprime_PR` 的界 `B < 36743^2` → `B < 42113^2`，
   `PR_ok` 的覆盖范围 `allg PR 1 36741 20` → `allg PR 1 42111 20`（内核编译量 x1.31）。

新模板由 `p2m_mk_tpl_ext3.py` 从 ext2 自动生成（12 处改动，逐条硬校验），
所以上游改了 ext2 也能一键重建 ext3。

验证（本地）：

* 放宽上限后 block 52677379 的 **holes: 0**（原来整块都是洞）；
* 候选 q 的证书：`R = 29696`（< 2^23）、`ps = []`、`fr = 1773410293`，
  `q < (F+1)^2` 与 Pocklington 阶条件均成立；
* 20 块重新生成后 `uncovered=0` 全部通过，`verify_sol.py` 全量回放 **0 异常**；
* solution 1012742 B（989 KB）< 1 MiB。

### 新增文件

| 文件 | 作用 |
|---|---|
| `p2m_tpl_ext3.lean` | ext3 框架模板（素数池 42112#、fOK 上限 1773504768） |
| `p2m_mk_tpl_ext3.py` | 从 ext2 模板自动生成 ext3（可复现，带硬校验） |
| `emit_cover20_tight_ext3.py` | ext3 版 emit（位布局与 ext2 完全一致，只换模板） |

### pipeline：覆盖洞自动回退

`p2m_chunk_pipeline_fast.py` 现在在证书阶段遇到 `no restorable q` 时，
会自动清掉该 chunk 的缓存块、**放宽 fr 上限并切到 ext3 模板**重跑一次，
不再需要人工判断。`P2M_FOK` / `P2M_EMIT` 两个环境变量可以手动指定。

### sweep 工作流的 matrix 输出修复

原写法

```bash
echo "matrix=$(python -c \"import json;print(json.dumps(...))\")" >> "$GITHUB_OUTPUT"
```

在 YAML block scalar 里嵌套引号会被吃掉，CI 报
`syntax error near unexpected token 'json.dumps'`，导致矩阵始终为空、
chunk job 全部 skipped。现在改成让调度器自己写：

```bash
python p2m_dispatch.py --cap 16 --max "${MAX_CHUNKS:-12}" --github-output
```

`p2m_dispatch.py` 新增 `--github-output`，把 `matrix=[...]` 一行直接追加到
`GITHUB_OUTPUT`，彻底绕开 shell 引号地狱。

### 新增坑位

11. **证书格式的 `fr` 是隐藏瓶颈**：`fr` 不打包，所以位布局看着「很宽裕」，
    真正的卡点是 `fOK` 上限与素数池范围。遇到 `no restorable q` 先去看候选 q 的 `q-1` 分解。
12. **洞不是「补一个 q」能解决的**：覆盖算法里的洞是「该 n 在候选集里一个 q 都没有」，
    报错文案「no restorable q」容易误导成「有 q 但被删了」。
13. **放宽 `fOK` 要同步扩素数池**：只改上限不改池，`prime_of_coprime_PR` 的
    `minFac <= 42112` 与 `gcd f PR = 1` 就推不出素性，Lean 会 CE。
### 补充：素数池扩大的「盲区」与二次 CE（2026-12-18 晚）

第一次按上面思路放宽 `fOK` 后提交，平台给了 **CE**，20 段 `seg` 全部
`decide` 成 false：

```
line 552: Tactic `decide` proved that the proposition
  RSFrame.seg 52677360000000 52677360995692 ... is false
```

原因：`fpool` 的最高层用素数池 `PR`。池从 36742 扩到 42112 之后，
**落在 `[36864, 42112]` 的素数 fr 变成了「池里的素数」**，
`gcd(fr, PR) != 1` → `fOK` 判 false → `certOK` 失败 → 整段 `seg` 为 false。
本地统计：20 段里 **627 条**记录踩在这个窗口里（每段 22~47 条），
所以 20 段全挂。

修法在模板侧，把阶乘层从 `191!` 提到 `205!`（上界 42436）：

```
def fpool (f : ℕ) : ℕ :=
  cond (Nat.blt f 9) (Nat.factorial 2) (cond (Nat.blt f 81) (Nat.factorial 8)
    (cond (Nat.blt f 6561) (Nat.factorial 80) (cond (Nat.blt f 31684) (Nat.factorial 177)
      (cond (Nat.blt f 42436) (Nat.factorial 205) PR))))
```

这样 `PR` 层只负责 `f >= 42436` 的情形，而这些 `f` 必然 `> 42112`（不在池里），
**盲区彻底消失**。不变式是：

> **PR 层的起点必须大于素数池覆盖的上界**，否则两者之间的素数会被 fOK 判 false。

`verify_sol.py` 已升级为**精确复刻** Lean 的 `fOK` 语义（从 solution 源码里
自动探测 `F_LIMIT / POOL_MAX / PR_TIER`，并断言 `PR_TIER > POOL_MAX`），
这类「生成器以为合法、Lean 侧不认」的错现在本地就能拦住 ——
第一版校验器只查 `fr <= 上限` 且 `fr` 是素数，漏掉了「fr 在池里」这一条。
### 补充二：emit 阶段的两个「低级但致命」错误（2026-12-18 晚）

第二轮 CE 报的是另一个错：

```
line 738: failed to synthesize instance of type class
  HDiv Prop ℕ ?m.136
```

原因不在 Lean，而在 **emit 脚本里的反斜杠**：命题那几行需要 Lean 的 `/\`，
Python 源码里必须写成 `'/\\'`（四个字符）。如果只写 `'/\'`，
Python 会把「反斜杠 + 换行」当成**续行**，于是命题被拼成一行：

```
exists (p : Nat), ... p /        exists (q : Nat), ... q /        n = p + q := by
```

`/` 后面没有反斜杠，Lean 就把它当成除法 —— 而左边是 Prop，于是报 `HDiv Prop ℕ`。

两次教训都指向同一件事：**本地校验器必须比生成器更强**。于是：

* `emit_cover20_tight_ext3.py` 在写文件后**断言**命题里的 `/\` 后面确实是
  「反斜杠 + 换行」，坏掉就直接失败，不会浪费平台额度；
* `verify_sol.py` 也加了同样的结构自检；
* `verify_sol.py` 升级为**精确复刻 Lean 的 fOK 语义**（见上一节）。

```bash
# emit 末尾的自检
assert 'Nat.Prime) p /' + chr(92) + chr(10) in body, 'statement /\\ broken'
assert '20000000) q /' + chr(92) + chr(10) in body, 'statement /\\ broken'
```

第 14 条坑位：**写 Lean 文件的 Python 源码里，反斜杠要数清楚**。
`'\'` 是两个字符（反斜杠 + 续行），`'\\'` 才是我们要的一个反斜杠。
