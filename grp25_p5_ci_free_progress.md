# grp25 part_5（54960000-54999999）· CI 额度用尽后的 CI-free 接手

> 用户 2026-12-22 指令：另一会话打 54000000-54999999 遇 CI 额度用尽。用户纠正：那块其实是 **grp25**（不是我推算的 grp26-30）。
> 方案：改成「AI 看到仓库后自己拉取并运行脚本，仍用 Kaggle 20 核算证书」。

## 战区真实状态（已查证，2026-12-22 20:25）

grp25 **part_5** = blocks **54960000-54999999**（commit `a9380b2` 权威），不是 grp26-30。
我原先按"每 grp 40000 块"推 grp26-30 是错的——实际区间归属看 theorem title / meta，不要按公式推。

| 层级 | 状态 |
|---|---|
| 父节点 `ed865f0f-cb84-5797-921f-fd0d90e7869c`（blocks 54960000-54999999） | **Proved** ✅ 收官 |
| 81 个 link（含 s72b 变体） | **81/81 Proved** |
| s79 / s80（20:20 时还 Open） | Kaggle 于 ~20:25 前证掉，**Proved** |
| p5 CI 腿 plan（1002 条） | 999 Proved，剩 1（k21605） |
| p5 Kaggle 腿 plan（1002 条） | 787 Proved，213 Open（Kaggle 20 核在清） |
| 全 p5 2002 chunk | 1786 Proved，214 Open（k21252-k31835 段，冗余重复节点） |

**结论：整个 54960000-54999999 区间已收官**（父节点 Proved）。剩余 214 个 Open chunk 是
k21xxx 段的冗余重复节点，link 归约已覆盖，不影响收官。

## Kaggle 20 核状态（未受 CI 额度影响）

- 5 worker `grp25-part5-cert-worker-s{0..4}o5` 今天 06:18 push，**当前全 RUNNING**。
- 早上 06:18 至今已把 Kaggle 腿从 558 未证清到 213——20 核正常干活。
- Kaggle 是云端算力，本就不占 CI 额度，所以 CI 额度用尽不影响它。

## CI-free 方案（用户的方案，已落地）

关键认知：CI 在本战区只做两件事——push Kaggle notebook（调度器）+ matrix 算证书（吃额度大户）。
两件都能本地做，Kaggle 20 核照旧。

已交付并 push（当前仓库 HEAD）：
- `run_fleet_local.py` — kaggle/local/all/status/stop 五种模式，参数化 shard 目录 + slug 前缀 + plan。
- `CI_FREE_RUNBOOK.md` — 运行说明。
- `watch_grp25_p5.py` + `chunk_plan_grp25_p5_open.json` — 盯守 + 未证 plan。
- 本地凭证就位：`~/.kaggle/access_token`(37B) + `/tmp/wz/key.txt`(196B) + kaggle 2.2.5。

本会话实测：用 `run_fleet_local.py local` 起了 5 核本地清证（214 个），跑起来后确认父节点已 Proved，
这些是冗余节点，已停掉本地清证进程，避免浪费算力。

## 经验教训

1. **区间归属不要按公式推**：gr25 覆盖 54960000-54999999，不是 uniform 40000/grp。以 theorem title / meta.json 为准。
2. **CI 额度用尽的判断**：GitHub API `total_count` 累计 700+ runs；当前无 in_progress/queued。
3. **CI-free 后 Kaggle 腿照常**：Kaggle 云端算力不占 CI 额度，只需本地 push notebook 即可续命。
4. **私有仓库的 Kaggle worker**：不能从 raw.githubusercontent 拉脚本（404），由 `gen_kaggle_fleet.py` 把脚本+plan base64 内联进 notebook，P2M key 从环境变量注入（本地喂 `/tmp/wz/key.txt` 即可，无需 GitHub secret）。
