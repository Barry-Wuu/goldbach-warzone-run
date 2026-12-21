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
