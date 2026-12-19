# Kaggle 云端算力接入 grp05（免费加 CPU 核）

> 结论先行：**Kaggle 免费 CPU notebook 是本项目最合适的"加核"平台**。4 核 / 30GB RAM、
> **CPU 无每周时长上限**、单会话 12h、可联网、可后台 `Save & Run All`、支持定时重跑。
> 本项目脚本纯 Python 标准库 + numpy（Kaggle 预装），无需 GPU，直接可跑。
> 配套 notebook：[`kaggle_worker_grp05.ipynb`](./kaggle_worker_grp05.ipynb)

---

## 1. 为什么要找"能加 CPU 核"的平台

grp05 有 **2004 个 chunk**，每个 chunk 要算 20 个块的 Pocklington 证书。
实测单块证书约 26–50s（4 路并行），瓶颈在 `make_cert × 32000 个 q` 的 CPU 密集计算。

上一轮调研过 factordb（分解服务）：q-1 命中率虽高，但本地 `factorint` 只要 2.4ms，
网络往返几十毫秒反而慢 20 倍，且其 Primo 证书格式与本项目的紧凑 `(R,f,e,a)` 布局不兼容
——**分解服务帮不上**。真正能提速的是**多搞几颗 CPU 核并行算**，这正是 Kaggle 这类平台提供的。

本地机器 5 核已跑满 6 worker（6×4 内层会超订阅，维持 6×4 最优）。Kaggle 每个 notebook
再给 4 核，开 2–4 个实例就是额外 8–16 核并行，**且提交是异步的，交完即走**，与平台验证队列
（真正的最终瓶颈）解耦——你只管算和交，平台慢慢验。

## 2. 平台额度调研（2026-12 实测/官方文档）

| 平台 | 免费 CPU | 单会话 | 每周时长 | 联网 | 后台长任务 | 适合本项目 |
|---|---|---|---|---|---|---|
| **Kaggle Notebooks** | **4 核 / 30GB** | **12h** | **CPU 无上限**（GPU 30h/周）| 需手机验证 | ✅ `Save & Run All` + 定时重跑 | **⭐ 最佳** |
| Google Colab 免费版 | 核数不固定/12GB | 12h | 不公布、动态 | ✅ | ❌ 关标签页即断、禁 SSH | 不适合无人值守 |
| GitHub Codespaces | 2 核 / 8GB | — | 60h/月 | ✅ | ✅ 完整终端 | 可备胎但核少 |
| Google Cloud Shell | 1 vCPU / 2GB | — | 50h/周 | ✅ | 会话有限 | 太弱 |

**关键**：Kaggle 免费 CPU **不计周配额**（只有 GPU/TPU 才计 30h/20h 周配额），
我们要的就是 CPU，选 Accelerator = None，可无限重跑。这是别的平台给不了的。
（注：社区反馈 GPU 实际可用时段受 peers 抢占影响，但我们根本不用 GPU，无此问题。）

## 3. 开跑步骤（每个 Kaggle 实例一次）

1. **准备账号**：注册 Kaggle → Settings → **验证手机号**（否则 Settings 里没有 Internet 开关）。
2. **建 secret**：Account → Create New Secret Token → 名称 `P2M_API_KEY`，值为 Prove2Me 的 API key。
3. **建 notebook**：上传 `kaggle_worker_grp05.ipynb`（Code → New Notebook → 导入 ipynb）。
4. **设置**：右侧 Settings → Internet = **On**，Accelerator = **None**。
5. **分片**（多实例时必做）：在 CONFIG 单元把 `KAGGLE_SHARD` 改成不同数字
   （如开 4 个实例：0/1/2/3，`KAGGLE_NSHARD=4`）。单实例保持默认 0/1 即可。
6. **运行**：`Save & Run All`。后台最长 12h，到时自动停（脚本设 11.5h 主动收尾）。

重跑本 notebook 即续跑：已 Proved 的 chunk 由平台状态自动跳过，state 缓存在
`/kaggle/working/wz/state/`（notebook 输出目录会保留 20GB）。

## 4. 去重与协同（三路并行不撞车）

本地持续池、s48 的 CI、Kaggle 云端 worker 同时在交，靠三层去重互不重复：

1. **分片**：Kaggle 实例按 `sum(ord(c) for c in key) % NSHARD` 取模，只处理自己那份；
   稳定哈希保证重启后分片不变。
2. **平台状态**：pipeline stage 0 查节点，`Proved` 直接 skip；等待验证期间每轮复查，
   中途被别人证完就标 `ACCEPTED (proved by another)` 退出——这条本地/CI/Kaggle 通用。
3. **区块级守卫**：`P2M_GUARD_LINKS=grp05_open_links.json` + `P2M_BLOCK_INDEX=block_index_grp05.json`，
   同区块的平行变体（b 变体等）只要有一个 Proved 就跳过，省核验额度。
4. **本进程内**：`_submitted` 集合避免对已提交节点重复投递（验证异步，不重复交）。

补充：`Save & Run All` 有一定的配额与调度限制，Kaggle 不公布可同时跑的 notebook 数量上限；
稳妥做法是开 2–4 个实例即可，太多会互相排队。

## 5. caveat / 注意事项

- **必须手机验证**：否则 Internet 开关灰色，拉不到脚本也调不了 API。
- **不占 GPU 配额**：Accelerator 保持 None；选 GPU 反而吃 30h/周配额且被抢占，无意义。
- **solution 体积**：单 chunk solution < 1MB（实测约 1.04MB 会触发超限，需靠 ext2/ext3 模板切换，
  脚本已内建自动回退）；Kaggle 20GB 输出空间足够。
- **API key 安全**：key 只存 Kaggle Secrets，notebook 里 `get_secret` 读取，绝不写死在源码。
- **平台验证队列仍是最终瓶颈**：Kaggle 只是让你"算得更快、交得更多"；ACCEPTED 的节奏由
  prove2.me 决定（约 5 并发）。用户策略是"只管交"，所以这里不追求平台吞吐。
- **网络**：Kaggle 访问 prove2.me 和 raw.githubusercontent.com 均可达（沙箱已验证 HTTP 200）。

## 6. 当前状态（2026-12-19 13:4x CST）

- **kaggle 算力全部转投 grp05**：grp14 的 CI 任务（sweep-grp14.yml）已停掉，
  kaggle worker 由 grp14/grp04 版统一改成 `kaggle_worker_grp05.ipynb` + `kaggle_fleet/grp05_worker_shard{0..4}of5.ipynb`。
- 抽样 160 个 chunk：grp05 **约 29.4% Proved**（1415 个左右待证），grp14 已 96%。
- CI 侧 `sweep-grp05.yml` 并发从 14 提到 20（账号级 job 上限），吃掉 grp14 让出的额度。
- 本 notebook + 本文档已生成，推送仓库后供后续 agent/用户直接使用。
