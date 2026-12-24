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

- `p2m_p8_struct.py` 的 `DEFAULT` 已是 8/250/5000；
  **bootstrap-part{6,7,8,9,10}.yml 改为直接读 `S.DEFAULT`**（2026-12-24 落地，
  此前这五个 workflow 仍写死 `nl, nc, lb = 20, 100, 2000`，所以实际建出来的还是 20 link）。
- 已建好的 grp 不受影响：每个 grp 的结构由 `p7_struct_<grp>.json` / `p8_struct_<grp>.json` 钉死
  （bootstrap 探测到已有 struct 就沿用，保证同一 grp 的 prep/sweep/link 结构一致）。
  part_6 的 grp22~grp25 已经是 20 link × 100 chunk × 2000 块且在收尾，不重切
  （重切等于作废已证成果）。

## 派发形状：必须是**平衡二叉**，不是扁平 by_cases 链（2026-12-24 实测）

link 的归约 sketch 要把 `b` 派发到唯一那个覆盖它的 chunk。三种形状实测：

| 形状 | chunk 数 | 平台结果 |
|---|---|---|
| 扁平 `by_cases` 链（每步 `by_cases hk : b < bound` + `exact`，全部平铺） | 100 | ACCEPTED |
| 扁平 `by_cases` 链 | 250 | CE |
| 「平衡分派」但 bullet 平铺（`rcases` 与 `exact` 同层，没嵌套） | 100 | `unsolved goals` / `case inl.inl.inl` |
| 「平衡分派」但 bullet 平铺 | 250 | CE |
| **平衡二叉 + 正确嵌套**（`p2m_sweep.balanced_lines`） | 100 | **SKETCH_ACCEPTED**（part_6 grp25 s17 实测） |

结论：

- 之前卡住 8 link 的**不是平台扛不住 250**，而是「平衡分派生成器」的 bullet 没嵌套
  ——两种形状都因为同一个 bug 挂掉，看起来像「250 超时」。
- 扁平链的证明项是 O(n²)（每步 exact 都把剩下的链塞进 else 分支）；
  平衡二叉树的证明项是 O(n)、深度 log2(n)（250 个 chunk -> 8 层），平台侧编译/展开都轻。
- 生成器：`p2m_sweep.balanced_lines()`，叶子处
  `exact <chunk> b hb (by omega) (by omega) n hn`（两个 omega 靠路径上的 `b < M` / `M <= b` 证出该 chunk 的区间条件）。

## 风险提示

250 个 import 的编译耗时 130~150 s（实测），平台硬上限 300 s —— 余量约 2 倍，
但**平台有并发负载时 100 个 import 也曾跑到 220 s**。所以：

- sketch 提交失败（ERROR/超时）时 sweep 会下一轮重投，负载降下来通常能过；
- 盯着 `p2m_sweep` 日志里的 `sketch <label> -> <status>`，出现 ERROR 连续两轮就要考虑回退到 20/100/2000。
