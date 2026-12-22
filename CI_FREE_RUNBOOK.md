# CI-free 战区驱动（CI 额度用尽后的替代方案）

## 背景

GitHub Actions 额度被多会话跑光（本仓库累计 700+ runs，另一会话打 54000000-54999999 时触发额度用尽）。
本战区里 CI 只干两件事，两件都能在本地做：

| CI 原来的活 | 是否吃 CI 额度 | CI-free 替代 |
|---|---|---|
| `kaggle-fleet.yml`：装 kaggle + push 5 分片 notebook 拉起 20 核 | 极少（调度器） | 本地 `python3 -m kaggle kernels push` |
| `chunks-*.yml`：matrix 50 job 自己算证书 | 大头 | 本地 5 核并行跑 pipeline |

**Kaggle 20 核是云端算力，本来就不占 CI 额度**，CI-free 后照旧用。

## 前提（本地凭证，已就位）

- `~/.kaggle/access_token` — Kaggle API token（37B）
- `/tmp/wz/key.txt` — P2M API key（196B）
- `python3 -m kaggle` 可用（2.2.5）

## 一条命令驱动

```bash
cd /tmp/goldbach-warzone-run
git pull --rebase origin main

# 场景 A：只拉起 Kaggle 20 核（分片目录 + slug 前缀参数化）
python3 run_fleet_local.py kaggle \
  --shard-dir 'kaggle_fleet/grpXX_shard{0,1,2,3,4}of5' \
  --slug-prefix '<kernel slug 前缀>'

# 场景 B：本地算证书（5 核并行，读 plan）
python3 run_fleet_local.py local --plan chunk_plan_<战区>.json

# 场景 C：两件都做
python3 run_fleet_local.py all \
  --shard-dir '...' --slug-prefix '...' --plan chunk_plan_<战区>.json

# 查状态 / 停 5 会话
python3 run_fleet_local.py status --slug-prefix '...'
python3 run_fleet_local.py stop   --slug-prefix '...'
```

## 参数化要点（给下一个会话）

- `--shard-dir`：Kaggle 分片 notebook 目录，支持 `{0,1,2,3,4}` 花括号（脚本内手动展开）。
- `--slug-prefix`：Kaggle kernel slug 前缀，delete/status 用。Kaggle 按 notebook 内 title 生成 slug，
  与 metadata id 不同——**必须先确认真实 slug**（用 `python3 -m kaggle kernels list --user wubarry`），
  否则 delete 会 403。
- `--plan`：证书 plan 文件（key → {tid, b0, link}）。本地算证书读它。
- `--workers`：本地并行路数（默认 5，本机 5 核 8GB）。
- 私有 kernel 的 `status` 接口会返回受限信息，不代表没在跑；以 push 日志 "successfully pushed" 为准。

## 与 CI 并存

CI-free 不排斥 CI：额度恢复后仍可 dispatch workflow。两路靠平台状态去重（Proved 跳过 / 中途被证即 ACCEPTED），
不重复提交。

## 战区进度（grp22 part_4，本会话收官）

- 50/50 chunk 全 Proved → s70/s76 全 Proved → part_4 父节点 `29792432-0b51-57eb-9a37-f8145e9dd212` **Proved**。
- 区间 53840000-53879999 完全收官。
