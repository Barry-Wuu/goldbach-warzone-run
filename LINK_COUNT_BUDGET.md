# link 数下限（part_8 每个 grp）

## 结论

**一个 grp 最少 8 个 link**（每 link 250 个 chunk / 5000 块）。默认已从 20 link 改成 8 link。

## 几何

一个 part_8 的 grp = 40000 个块 = **2000 个 chunk**（证书粒度固定 20 块/chunk）。
link 层只是把 2000 个 chunk 分组，不改变块覆盖，所以问题变成：
**一次 proof-sketch 最多能 import 多少个 chunk 模块？**

## 硬约束：平台 300 秒 import 编译上限

平台解析 proof-sketch 的 import 时要编译这些模块，超过 300 秒就报：
`Failed to resolve platform imports: Module compilation timed out after 300s`
（2026-12-23 实测，同一条报错在 300 / 400 / 2000 三档都出现）。

实测（part_8 grp05，import 的是**已证** chunk 模块，即带完整证书体的重模块）：

| 每 link 的 chunk 数 | import 编译耗时 | 结果 |
|---|---|---|
| 100 | 68 s（另一轮 220 s，平台有并发负载时） | 通过 |
| 200 | 120 s | 通过 |
| 250 | 130 ~ 150 s（两次） | 通过 |
| 300 | > 300 s | ERROR 超时 |
| 400 | > 300 s | ERROR 超时 |
| 2000（全是未证、只有陈述的轻模块） | > 300 s | ERROR 超时 |

要点：

- 瓶颈是**模块个数**，不是证明体大小 —— 2000 个「只有陈述、没有证书」的轻模块同样超时。
- 边际成本约 0.5 s/重模块（含约 25~50 s 固定开销）。
- 250 个 chunk 是实测能过的最大值（300 就超时）。

## 由此得到的 link 数

| link 数 | 每 link chunk 数 | 判定 |
|---|---|---|
| 1 | 2000 | 不可行（实测超时） |
| 2 | 1000 | 不可行 |
| 4 | 500 | 不可行 |
| 5 | 400 | 不可行（实测超时） |
| 8 | 250 | **可行（地板）**，130~150 s，约 2 倍余量 |
| 10 | 200 | 更保守，120 s |
| 20 | 100（2026-12-23 之前的默认） | 68 s，最保守 |

所以：**8 个 link 是地板，10 个是留 3 倍余量的保守值**。默认取 8。

## 影响范围

- 改动：`p2m_p8_struct.py` 的 `DEFAULT`（20/100/2000 → 8/250/5000）。
- 已建好的 grp 不受影响：每个 grp 的结构由 `p8_struct_<grp>.json` 钉死
  （grp07~grp15 = 20/100/2000，grp05/grp06 = 平台既有的 80/25/500）。
- 新 grp（grp16 起）走 bootstrap-part8.yml 的 resolve()，自动采用 8 link。
- link sketch 的分派方式不用改：`p2m_sweep.sketch_missing` 用的是扁平 `by_cases` 链
  （平台实测 ACCEPTED，深度靠 `set_option maxRecDepth 200000` 兜），250 个 chunk 没问题。
