# Kaggle 开满会话 · grp05 证书完成时间估算

> 2026-12-19 起，仓库里的 kaggle 算力**全部转投 grp05**：
> grp14 的 CI 任务（`sweep-grp14.yml`）已停掉，kaggle worker（原 grp14/grp04 版）
> 统一改成 `kaggle_worker_grp05.ipynb` 与 `kaggle_fleet/grp05_worker_shard{0..4}of5.ipynb`。
> CI 侧 `sweep-grp05.yml` 的 `max-parallel` 同时从 14 提到 20，吃掉 grp14 让出的并发额度。

## 1. 核数与并发会话（实测）

| 问题 | 结论 | 依据 |
|---|---|---|
| 一个 CPU 会话几核？ | **4 核 / 30GB RAM** | Kaggle 官方文档：`Accelerator=None` 时 CPU notebook = 4 核、30GB |
| CPU 有每周配额吗？ | **没有**（GPU 才 30h/周、TPU 20h/周） | 官方 Weekly quota 一栏 CPU 写 None |
| 单会话最长多久？ | **12 小时**（`Save & Run All` 后台跑不受浏览器关闭影响） | 官方文档 |
| 能同时开几个会话？ | **实测硬上限 5 个 batch CPU 会话** | 2026-12-19 实测：推第 6 个报 `Maximum batch CPU session count of 5 reached` |
| 占 GPU 配额吗？ | 不占（保持 `Accelerator=None`） | 官方 GPU 配额规则 |

**所以**：开满 = 5 个 CPU notebook 会话 × 4 核 = **20 核并行**（免费账号上限）。

## 2. 实测基准（沙箱本地真实测量）

| 量 | 实测值 | 来源 |
|---|---|---|
| 单块证书纯 CPU | **~7s** | `/usr/bin/time` 跑 `p2m_block_cover_fast.py`（6.76/6.78/7.24s） |
| 单 chunk（20 块）证书 CPU | **~140s** | 20 × 7s（CI 实测 56–202s，含并发争抢） |
| emit + 本地重放 | ~5s CPU，可忽略 | emit 0.15s + verify 0.47s |
| solution 体积 | ~1.04MB（中位 1041286 B） | 296 个 state 文件 |
| Kaggle 单会话理论上限 | 4/140×3600 ≈ **103 chunk/h** | 4 核独占 |

扣掉提交往返、网络、平台验证排队、会话 12h 中断，按 **50%/60%/70% 有效系数**估算。

## 3. grp05 当前量与完成时间估算

- 平台抽样 160 个 chunk（2026-12-19 13:4x）：**约 29.4% Proved**，
  即 2004 个里剩 **~1415 个**待证（另有 CI 链同时在推，实际剩余会持续下降）。
- 每会话有效吞吐 = 103 chunk/h × 系数，5 会话合计：

| 会话数（核数） | 系数 50% | 系数 60% | 系数 70% |
|---|---|---|---|
| 3 会话（12 核） | 9.2 h | 7.6 h | 6.5 h |
| 5 会话（20 核，开满） | **5.5 h** | **4.6 h** | **3.9 h** |

**结论**：开满 5 会话（20 核），grp05 剩余证书约 **4–5.5 小时**算完并交完；
CI（20 并发）同时推进，实际更快。

⚠️ 两个诚实的前提：
1. **证书算完 ≠ 平台全部 ACCEPTED**。prove2.me 验证队列是最终瓶颈（约 5 并发），
   历史实测约 350–470/h 完成；"交完"之后平台消化可能再拖 1–3h。
2. **12h 会话上限**：每会话跑 11.5h 自动停。按上面估算一轮就够；
   若中途掉线，重跑对应 shard 的 notebook 即可（已 Proved 自动跳过）。

## 4. 开满操作清单（用户侧，约 10 分钟）

1. Kaggle 验证手机号；Account → Create Secret Token `P2M_API_KEY`（值为 Prove2Me API key）。
2. 把 `kaggle_fleet/grp05_worker_shard0of5.ipynb` … `shard4of5.ipynb` 共 5 份
   分别 New Notebook 导入（每份 CONFIG 已预置 shard 0..4 / NSHARD=5，无需改）。
3. 每份：Settings → Internet = On、Accelerator = None。
4. 5 份依次 `Save & Run All`（后台会话，关网页也继续）。
5. 观察任一份日志：`pool started: 4 workers` + `scan proved=...` 持续上涨即正常。

**CLI 推送（2026-12-19 实测可用）**：`kaggle kernels push -p <dir> -t 41400` 即可，
`kernel-metadata.json` 需带 `is_private: true` / `enable_internet: true` / `enable_gpu: false`。
**注意**：当前账号没有配置 Kaggle Secret（notebook 会报"未找到 P2M_API_KEY"），
CLI 也无法创建 Secret，所以推送副本在 cell 2 里内嵌 P2M key 作兜底
（仅私有 notebook，仓库源码不含该值）。Secret 建好后内嵌值可删。
另外：**删除 kernel 会立即终止它正在跑的会话**，这是目前唯一能停会话的 API 手段
（`kaggle kernels delete`，用于把额度从旧战区腾给 grp05）。

想开更多分片（不推荐，超过 5 个会话会被 Kaggle 拒绝）：
改 `KAGGLE_SHARD` / `KAGGLE_NSHARD` 即可，分片用稳定哈希，重启不变、互不重复。

## 5. 关键文件

- `kaggle_worker_grp05.ipynb` —— 单份通用版（CONFIG 从 env 读，可改 shard/ns）
- `kaggle_fleet/grp05_worker_shard{0..4}of5.ipynb` —— 开满 20 核的 5 份分片版
- `KAGGLE_CLOUD_COMPUTE.md` —— 平台额度调研与协同去重说明
- `kaggle_fleet_guard.py` —— 5 会话掉线自动补位守护（抽样 `chunk_plan_grp05.json` 判定收官）
