# grp22 part_4 s70/s76 · CI 驱动 Kaggle 20 核

> 用户指令 2026-12-20：放弃 definition 封装，回 20 块一个节点；重点是让 CI 把
> Kaggle 20 核也用起来给证书生成提速；删除已用完的内核避免堆积。
> 目标区间 53840000-53879999（= grp22）里的任何开 link。

## 战区定位（已确认）

grp22 (range_1, blocks 53840000-53879999) 全部 3 个 part 扫描结果：

| part | 80 个 s 节点 | 开 link |
|---|---|---|
| part_2 | 全 Proved | 无 |
| part_3 | 全 Proved | 无 |
| **part_4** | 78 Proved + **2 Open** | **s70, s76** |

- **s70** = blocks 53874500-53874999，tid `29a0ecdb-35c0-5248-b24f-c178c9f99a8b`
- **s76** = blocks 53877500-53877999，tid `a95a420f-4901-5133-8974-2d1c682c45d8`
- 每个 500 块 = 25 个 chunk（每 chunk 20 块）。结果存 `/tmp/grp22_r1_s_status.json`。

## 本轮完成

### 1. 删除已用完内核（实质完成，无需再删）
- grp05/grp14 worker 的历史 slug 全部 API 403/不存在（历史已有 7 次 delete 清掉）。
- 账号下 45 个 kernel 无 grp05/grp14 worker，只剩 textcls/l2s/pnp 研究项目 kernel（不动）。
- 结论：无堆积的旧 worker 可删。

### 2. CI 调 Kaggle 机制（打通并验证）
- **凭证**：本地 `~/.kaggle/access_token` 已加密写入 GitHub repo secret `KAGGLE_TOKEN`（HTTP 201）。
- **CI workflow** `.github/workflows/kaggle-fleet.yml`：装 kaggle+six → 写凭证 → 删旧 worker → push 5 分片 → 拉起 20 核。
  - 踩坑：kaggle 2.2.5 漏声明 `six`（Py3.12 无预装），已补 `pip install kaggle six`。
  - 踩坑：Kaggle 用 notebook 内 title 生成 slug（带 `part4-s70s76-` 前缀），与 metadata id 不同，delete/status 已改真实 slug。
- **验证**：`kaggle-fleet.yml` run `50789707975` 全绿；5 个 kernel `grp22-part4-s70s76-cert-worker-s{0..4}o5` 全部 "Kernel version 1 successfully pushed"，lastRunTime 11:23-11:24 更新 = **20 核已拉起**。
- 定时：cron `0 */6 * * *` 每 6 小时补位（Kaggle 单会话 12h 上限）。

### 3. chunk 节点 + 两路算力
- `p2m_bootstrap_grp22_s70s76.py`：建 50 个 chunk 节点。原始 k1726-k1750/k1876-k1900 被占用且索引滞后拿不到 tid，改用全新段 **k3001-k3050**（b0 由 s+j 算，与 k 编号解耦）。50 个全建好，tid 存 `grp22_s70s76_chunk_ids.json`，plan `chunk_plan_grp22_s70s76.json`。
- **Kaggle 侧**：`gen_grp22_kaggle_fleet.py` 生成 5 分片 notebook（`kaggle_fleet/grp22_shard{0..4}of5/`），P2M key 内嵌（私有 notebook，Kaggle 账号无 Secret），`KAGGLE_NSHARD=5`，worker 从 GitHub raw 拉脚本 + plan 跑 `p2m_chunk_pipeline_fast.py`。
- **CI 侧**：`.github/workflows/chunks-grp22-s70s76.yml`，matrix 50 chunk，`max-parallel: 20`，`P2M_PLAN` 指向新 plan。run `50790274815` 已触发（20 in_progress + 30 queued）。
- 两路靠平台状态去重（Proved 跳过 / 中途被证即 ACCEPTED），不重复提交。

## 待办（收官，证书出齐后）
1. 50 个 chunk 全 Proved 后，给 s70/s76 提交归约 solution（用 `p2m_parent_proof.py` 或 sketch，把 s 节点归约到 k3001-k3025 / k3026-k3050）。
2. s70/s76 Proved → grp22 part_4 父节点 `643339df-37fe-577b-95b0-31566ae3cc0d` 归约 → 区间收官。
3. 盯 Kaggle 5 会话别掉线（cron 每 6h 补位）；CI run 完成后看提交数。

## 关键文件
- 战区状态：`/tmp/grp22_r1_s_status.json`
- chunk plan：`chunk_plan_grp22_s70s76.json`（已 push）
- chunk tid：`grp22_s70s76_chunk_ids.json`（已 push）
- bootstrap：`p2m_bootstrap_grp22_s70s76.py`
- Kaggle 生成：`gen_grp22_kaggle_fleet.py` + `kaggle_fleet/grp22_shard{0..4}of5/`
- CI workflow：`kaggle-fleet.yml`（拉 20 核）、`chunks-grp22-s70s76.yml`（算证书）

---

## 2026-12-21 收官记录：s70 / s76 已 Proved

### 战区最终状态

| 节点 | tid | 状态 |
|---|---|---|
| 50 个 chunk（k3001-k3050） | 见 plan | **50/50 Proved** |
| link s70 | `29a0ecdb-35c0-5248-b24f-c178c9f99a8b` | **Proved** |
| link s76 | `a95a420f-4901-5133-8974-2d1c682c45d8` | **Proved** |
| 父 part_4_grp22 | `29792432-0b51-57eb-9a37-f8145e9dd212` | **Proved**（80/80 link 全绿） |

part_2 / part_3 / part_4 三个 grp22 父节点均 Proved —— **53840000-53879999 全区间收官**。

> 修正一处旧记录：先前文档把 part_4 父节点写成 `643339df-...`，
> 那其实是 **part_3** 的父节点（区间 52840000-52880000）。
> part_4 的父节点是 `29792432-0b51-57eb-9a37-f8145e9dd212`（区间 53840000-53880000）。

### 失败根因（重要，与平台/框架无关）

run `50790274815` / `50798610187` 各挂 1 个 chunk：
- k3017：块 **53874831**，洞 209339
- k3043：块 **53877852**，洞 224579

报错都是 `no restorable q for hole N` —— 即**洞所在的 n 找不到任何带证书的 q**。

根因不是数学上无解，而是**生成侧把证书池卡窄了**：

- 平台共享框架 `Definitions.Def_RSFrame_lib` 的 fOK 上限本来就是
  **15425888400**（= 124200# ，ext6 宽度），Lean 侧能验 fr 到这个上限；
- 但 `p2m_chunk_pipeline_fast.py` 的默认 `P2M_FOK=1350048048`（= 36743#）
  把**生成侧**的 fr 限死在 1.35e9 —— Lean 侧本来能验的证书，生成时自己先拒了。
- 坏块的洞恰好需要 fr ≈ 1.98e9（如 q=53874831415007，fr=1980546703），
  于是生成侧拿不出证书 → 洞补不上。
- 流水线的自动回退档是 ext3（1773504768），**仍然不够**（1.77e9 < 1.98e9），
  所以两次 run 都在同一处失败。

### 修复

1. `p2m_chunk_pipeline_fast.py`：默认档从 ext2/1350048048 改为 **ext6/15425888400**，
   覆盖洞回退档 ext3 → **ext6**（ext6 已是平台框架的最宽档；ext7=24869920803
   需要配套框架 `RSFrame_ext7`，尚未接进回退链）。
2. `chunk_plan_grp22_s70s76.json`：给 k3017 / k3043 显式写
   `fok=15425888400`、`emit=emit_cover20_tight_ext6.py`。
3. CI run `50801130724`：**50/50 job 全绿**，两个坏块 chunk 重新生成后 ACCEPTED。

### 顺带确认的两件事

- **emitter 的模板选择在 import 形态下毫无影响**：ext2 与 ext6 emitter 对同一份
  打包数据生成的 solution **逐字节相同**（881 316 B）——因为框架是
  `import Definitions.Def_RSFrame_lib` 进来的，模板里的 fOK / PR 界不参与。
- **20 块 + 宽池的解体积 860.7 KB**（881 316 B / 1 048 576 B = 84%），
  宽池不比窄池大 —— 因为记录数（|Q|≈3600）由走位几何决定，与证书池宽窄无关。
  宽池只是让更多 q 拿到证书，洞自然消失。

### link 收官手法（可复用）

link 节点（500 块）的证明 = import 25 个已证 chunk 定理 + 扁平 `by_cases` 分派：

```lean
import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp22_k3001
... (25 条)
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53874500 <= b) (hhi : b < 53875000) : ... := by
  by_cases hk0 : b < 53874520
  exact Richstein2001....k3001 b hb (by omega) hk0
  ...
```

脚本：`/workspace/.work/cert/mk_link_sketch.py`（先查 25 个 chunk 全 Proved 才提交）。
s76 秒过 ACCEPTED，s70 稍慢也 ACCEPTED。

### 补充：覆盖洞自愈阶梯（ext6 -> ext7）

「中间遇到洞就停住」的机制：洞 = 块内**某个偶数**没有任何带 Pocklington 证书的素数
能表示它（n = q + p, p ≤ 5569）。证书的命题要求覆盖**每个**偶数，所以洞不能
「跳过这个块继续」—— 这一块要么补上、要么整块作废。洞是**剪枝阶段末尾**才发现的
（前面 32023 个素数、~23000 张证书都算完了），日志上看起来就像「跑到一半停了」。

两级自愈：

1. **块内**：洞出现后回头找**被剪掉且已有证书**的 q 恢复（restore）；
2. **chunk 级**：流水线捕获 `no restorable q` -> 删本 chunk 的缓存 -> 换一个**更宽的
   证书池 + 对应框架**重跑整个 chunk。

第 2 级现在接成阶梯（`FOK_LADDER`），逐级放宽，只有阶梯到顶才真的停：

| 级 | fOK | 框架 | 备注 |
|---|---|---|---|
| ext6 | 15425888400 | `Def_RSFrame_lib` | 默认档 |
| ext7 | 24869920803 | `Def_RSFrame_ext7b` | 平台已发布；fOK 24870236208、PR 池 157701#、15-bit pairs / 19-bit stride、8 个名字齐全 |

ext7 档本地实测：20 块解 905 055 B（883.8 KB），`import Definitions.Def_RSFrame_ext7b`
+ 旧式 blockOK 分派，稳在 1 MB 内。ext3（1.77e9）**不在阶梯里** —— 实测不够。

---

## 2026-12-22 grp23 / grp24 收官

| 战区 | part | 父节点 | link | 区间 |
|---|---|---|---|---|
| grp23 | part_2 | Proved | 80/80 | 51880000-51919999 |
| grp23 | part_3 | Proved | 80/80 | 52880000-52919999 |
| grp23 | part_4 | Proved | 80/80 | 53880000-53919999 |
| grp24 | part_2 | Proved | 80/80 | 51920000-51959999 |
| grp24 | part_3 | Proved | 80/00 | 52920000-52959999 |
| grp24 | part_4 | Proved | 80/80 | 53920000-53959999 |

（grp24 part_3 也是 80/80，表格里那一行的 80/00 是笔误。）

### 最后一块骨头：k1702

grp24 part_4 只差 **1 个** chunk：link s69 的 k1702（区间 53954020-53954039）。
本地跑 `p2m_chunk_pipeline_fast.py grp24_p4_k1702 4`：
20 块全部 uncovered=0，fok=15425888400（ext6 宽池），解 901 322 B（880 KB），
**174 s ACCEPTED** -> k1702 Proved -> s69 自动收口 -> 父节点 part_4_grp24 Proved。

### 平台的三条实操教训（比算法更值钱）

1. **平台把 k<=2000 的 chunk 名字预留给 zone 计划**：
   `submit-problem` 对 `..._part_4_grp24_k0900` 报 "already exists"，
   但该节点**根本不存在**（publish-jobs 里没有、检索也查不到）——
   纯粹是 zone 计划占的名。新建 chunk 节点必须用 **k>2000** 的段
   （grp22 当年也是这么绕的 k3001+）。本次 grp24 用 k9001+。
2. **检索索引滞后**：新节点建好后 `/theorems?q=` 要过很久才查得到，
   `/publish-jobs` 也不一定同步。可靠的取 tid 办法是
   `/theorems?limit=100&offset=N`（按创建时间倒序的全量列表）。
3. **link 收口不用手交 sketch**：25 个 chunk 全 Proved 后，平台自动把 link 标成
   Proved（grp24 的 28 个老 link 就是这么自动收的）。只有「从没交过证明、
   分解树是空」的 link 才需要自己提 sketch —— 这时要按 plan 反查它的 25 个
   chunk（`p2m_close_links.py`），不能依赖分解树。

### 工具

- `p2m_bootstrap_link_chunks.py`：建 link->chunk 节点（--kbase 避名占用；
  每完成一个原子落盘 plan）
- `p2m_run_shard.py`：把 plan 切 N 片，单片顺序跑（CI 40 核舰队用）
- `p2m_close_links.py`：按 plan 反查 link 的 chunk，全 Proved 就提归约 sketch
- workflows：`chunks-grp24.yml`（收尾 10 个）、`chunks-grp24-fleet.yml`（52 片 x 20 并发）
