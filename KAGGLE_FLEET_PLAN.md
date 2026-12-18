# Kaggle 开满会话 · grp14 证书完成时间估算

> 针对"每会话 4 核吗？能同时开多个会话吗？开满后多久算完 grp14 证书？"

## ⚡ 实测更新（2026-12-19 07:5x CST）——已用真实 token 开跑

用户提供了 Kaggle API token（`KGAT_`，账号 `wubarry`），已实际登录并开跑：

- **探测 notebook 完全跑通**：Kaggle 能 raw 拉脚本、import（Python 3.13）、
  调 prove2.me API（status 返回 Proved）、抽样进度正常。证明整条链路可用。
- **实测硬上限：免费账号同时最多 5 个 batch CPU 会话**（推第 6 个时报错
  `Maximum batch CPU session count of 5 reached`）。**官方从未公布这个数字**，
  这是实测得出——推翻了下面"社区实测可多开"的模糊说法。
- **已推送并运行 5 个 worker**（`grp14-cert-worker-s0o6` … `s4o6`，
  各 `-t 41400` = 11.5h），全部 `KernelWorkerStatus.RUNNING`，**即 5×4 = 20 核开满**。
- 分片配置：5 个 worker 按 `sum(ord(c)) % 5` 各领 1/5 的 chunk，互不重复；
  第 6 份 `s5o6` 作备胎（某会话结束/失败后补位），本地已构建未推。
- **P2M key 内嵌在 private notebook 源码**（CLI 无法建 Kaggle Secret 的折中；
  private + 勿 fork）。
- 进度：开跑前后抽样 540 → 570 Proved（Kaggle 刚开始贡献）。

**修正后的开满估算（5 会话 = 20 核 + 本地 5 核）**：剩 ~1430 chunk，
按每会话有效 50/60/70% × 103 chunk/h + 本地 94/h：
合计约 402/464/527 chunk/h → **约 2.7–3.6h 交完**（中位 ~3h）。与下表 6 会话量级相近，
因为上限卡在 5 而非 6，且下方系数本就保守。

---

## 1. 核数与并发会话（先回答事实）

> 注：下表中"并发上限"一栏已被上方实测更新修正为 **5 个会话硬上限**。

| 问题 | 结论 | 依据 |
|---|---|---|
| 一个 CPU 会话几核？ | **4 核 / 30GB RAM** | Kaggle 官方文档：CPU notebook = 4 cores、30GB；`Accelerator=None` 时如此 |
| CPU 有每周配额吗？ | **没有**（GPU 才 30h/周、TPU 20h/周） | 官方文档 Weekly quota 一栏 CPU 写的是 None |
| 单会话最长多久？ | **12 小时**（`Save & Run All` 后台跑不受浏览器关闭影响） | 官方文档 |
| 能同时开多个会话吗？ | **能**。官方未公布 CPU 会话并发上限；社区实测可同时跑多个 | 官方"未公布 notebook 调度上限"；社区多会话实践 |
| 占 GPU 配额吗？ | 不占（保持 `Accelerator=None`） | 官方 GPU 配额规则 |

**所以**：开满 = 开 N 个 CPU notebook 会话，每个 4 核 = **4N 核并行**。
我这边没有你的 Kaggle 账号凭据，无法代你登录启动；但 `kaggle_fleet/` 下已备好
6 份预置分片 notebook（shard 0..5 / NSHARD=6），你上传后逐个 `Save & Run All` 即开满 24 核。

## 2. 实测基准（沙箱本地真实测量，非拍脑袋）

| 量 | 实测值 | 来源 |
|---|---|---|
| 单块证书纯 CPU | **~7s**（3 块实测 cpu 6.76/6.78/7.24s） | `/usr/bin/time` 跑 `p2m_block_cover_fast.py` |
| 单 chunk（20 块）证书 CPU | **~140s** | 20 × 7s |
| emit + 本地重放 | ~5s CPU，可忽略 | 实测 emit 0.15s + verify 0.47s |
| solution 体积 | ~1.04MB（中位 1041286 B） | 296 个 state 文件 |
| 本地 5 核 6 worker 实测吞吐 | **~94 chunk/h**（单 chunk 墙钟中位 229s） | 池日志 + `certs_secs` 分布 |
| 当前进度 | **~540/2000 Proved，剩 ~1460** | 200 节点 API 抽样 |

Kaggle 单会话 4 核独占、理论上限 = 4/140×3600 ≈ **103 chunk/h**；
扣掉提交往返、网络、平台验证排队、会话 12h 中断，按 **50%/60%/70% 有效系数**估算。

## 3. 完成时间估算（剩余 1460 chunk，本地池持续跑叠加）

每会话有效吞吐按 103 chunk/h 乘系数，本地池按 94 chunk/h 持续计：

| Kaggle 会话数（核数） | 系数 50% | 系数 60% | 系数 70% |
|---|---|---|---|
| 1 会话（4 核） | 10.0 h | 9.4 h | 8.8 h |
| 2 会话（8 核） | 7.4 h | 6.7 h | 6.1 h |
| 4 会话（16 核） | 4.9 h | 4.3 h | 3.8 h |
| **6 会话（24 核，开满）** | **3.6 h** | **3.1 h** | **2.8 h** |

**结论**：开满 6 会话（24 核），grp14 剩余证书**约 3 小时**算完并交完；
加上本地池与 s48 的 CI 一起交，实际大概率落在 **2.5–3.5 小时**。

⚠️ 两个诚实的前提：
1. **证书算完 ≠ 平台全部 ACCEPTED**。prove2.me 验证队列是最终瓶颈（约 5 并发，
   每 8 分钟出 3–4 个 ACCEPTED）。"交完"约 3h，但平台把它全部验成 Proved 还要排队，
   实测历史约 350–470/h 完成，量级上证书不再卡住，平台消化可能再拖 1–3h。
2. **12h 会话上限**：每会话跑 11.5h 自动停。3h 内能算完一轮，无需担心中断；
   若开不满/中途掉线，重跑对应 shard 的 notebook 即可（已 Proved 自动跳过）。

## 4. 开满操作清单（你侧，约 10 分钟）

1. Kaggle 验证手机号；Account → Create Secret Token `P2M_API_KEY`。
2. 把 `kaggle_fleet/grp14_worker_shard0of6.ipynb` … `shard5of6.ipynb` 共 6 份
   分别 New Notebook 导入（每份 CONFIG 已预置 shard 0..5，无需改）。
3. 每份：Settings → Internet = On、Accelerator = None。
4. 6 份依次 `Save & Run All`（后台会话，关网页也继续）。
5. 观察任一份日志：`pool started: 4 workers` + `scan proved=...` 持续上涨即正常。

想开更多/更少：用 `NS` 环境变量重跑 `gen_kaggle_fleet.py` 生成对应份数
（如 `NS=8` 生成 8 份 shard 0..7）。注意 Kaggle 对同时运行的 notebook 数可能有隐性限制，
Suggested 先 4–6 份试，稳了再加。

## 5. 关键文件

- `kaggle_worker_grp14.ipynb` —— 单份通用版（CONFIG 从 env 读，可改 shard/ns）
- `kaggle_fleet/grp14_worker_shard{0..5}of6.ipynb` —— 开满 6 会话的分片版
- `KAGGLE_CLOUD_COMPUTE.md` —— 平台额度调研与协同去重说明
- 生成脚本：`gen_kaggle_fleet.py`（`NS=N` 派生 N 份）
