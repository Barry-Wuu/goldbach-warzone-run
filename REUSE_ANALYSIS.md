# 证明体里 `theorem cov` 的 20 坨策略：能不能复用？

（2026-12-21，实测数据来自真实打包块 52129440..52129459，ext6 模板，
上限 1 048 576 B）

## 1. 「20 坨」是什么

一份 20 块证明体的 `RSData` 段里，每块各有一坨：

**旧式（ext2 / ext3 / ext4 / ext5，以及 ext6 改造前）**

```lean
def D0 : List Nat := [0x..., ...]                      -- 块数据
theorem S0 : RSFrame.seg  ... = true := by decide +kernel
theorem F0 : RSFrame.finOK ... = true := by decide +kernel
-- cov 证明里，这 3 行策略重复 20 遍：
have hI0 : RSFrame.Inv ... := RSFrame.inv_init ... (by norm_num) (by norm_num)
have hS0 := RSFrame.seg_sound _ _ _ _ _ _ _ S0 hI0
exact RSFrame.fin_sound _ _ _ _ F0 hS0 n (by omega) (by omega) hn3
```

**复用式（远端 ext6 已改造）**

```lean
def blockOK (b peOff Me fuel : Nat) (d : List Nat) : Bool := ...   -- 框架侧检查，写 1 份
theorem blockOK_cov (b peOff Me fuel : Nat) (d : List Nat)          -- 框架侧声性，写 1 份
    (h : blockOK ... = true) : ∀ n, b*10^6 ≤ n → n < b*10^6+10^6 → n % 2 = 0 → RSFrame.Cov n := ...
-- 每块只剩 1 行：
theorem B0 : blockOK 52129440 <peOff> <Me> <fuel> D0 = true := by decide +kernel
-- cov 证明里每块 2 行分派：
by_cases hb0 : n < 52129440 + 10^6
exact blockOK_cov _ _ _ _ _ B0 n (by omega) (by omega) hn3
```

## 2. 实测体积（真实块数据）

| 形态 | 总字节 | 行数 | per-block 数据 | per-block 检查 | cov 分派 | **策略本体** |
|---|---|---|---|---|---|---|
| 旧式 S/F | 1 001 388 | 196 | 932 617 (93.1%) | 60 030 (6.0%) | 2 853 (0.3%) | **1 682（20 份）** |
| 复用式 blockOK | 965 470 | 104 | 932 617 (96.6%) | 29 380 (3.0%) | 2 016 (0.2%) | **206（1 份）** |

复用式比旧式省 **35 918 B（3.6%）**，行数 196 → 104。

## 3. 直接收益：每节点 20 块 → 21 块

实测边际（19 块 vs 20 块）：**48 534 B / 块**。

| 形态 | 20 块 | 21 块 | 22 块 |
|---|---|---|---|
| 旧式 S/F | 1 001 388 (95.5%) | ≈1 049 922 → **超限 1 346 B** | 超限 |
| 复用式 blockOK | 965 470 (92.1%) | ≈1 014 004 (96.7%) **合规** | ≈1 062 538 → 超限 13 962 B |

即：**复用式解锁 21 块/节点（+5% 密度）**；旧式卡在 20 块。

## 4. 还能不能再压？

剩下的重复只有 **20 路 `by_cases` 分派（2 016 B，0.2%）**。可以再折成 1 行：

* 用块号算术定位：`i = (n - B0*10^6) / 10^6`（区间等长，块号可算）；
* 框架侧给一条通用引理：`cov_at (B0+i) hi (allOK i) n hb hb2 hn3`；
* 每块的 `theorem B{i}` 也能并成一条 `∀ i ∈ Finset.range NB, blkOK i = true := by decide +kernel`（需把数据改成列表）。

但合计只值 ~2 KB / 0.2%，**离 22 块还差 13 962 B**，不值得动；
而且单条巨型 `decide +kernel` 有 heartbeat 风险，20 个独立 goal 更稳。

## 5. 真正的瓶颈：96.6% 是块数据，不是策略

`def D{i}` 的 hex 块数据 = 932 617 B / 20 块 = **46.6 KB/块**。
这是该块独有的筛法数据，无法在块间复用，也没法靠「策略复用」省掉。

两条画风的密度对比：

| 画风 | 每块边际 | 每节点块数（1 MB） | 依据 |
|---|---|---|---|
| RSFrame（Pocklington 记录） | 48.5 KB | 21（复用式） | 本文档实测 |
| GoldbachBatch（试除法 + wheel） | ~9.4 KB | ~102 | `chunk_3_part_1_b150000260_to_150000361` 实测 1 044 340 B / 102 块 |

**结论：策略复用已经做尽（3.6%），再压分派也只 0.2%；四亿块的密度杠杆在编码方式
（GoldbachBatch 约 5 倍），不在策略写法。**

## 6. 各档位现状（origin/main @ e426ca3）

| 发射器 | 形态 | 共享框架 import |
|---|---|---|
| ext2 | 旧式 S/F | 否（窄框架内联，体积本来够） |
| ext3 | 旧式 S/F | 否（同上） |
| ext4 | 旧式 S/F | 是（可 env 切换） |
| ext5 | 旧式 S/F | 否 |
| ext6 | **blockOK 复用式** | 是（默认 RSFrame_lib） |

**可执行的下一步**：把 blockOK 复用式回灌 ext2/ext3/ext4/ext5，
每档位从 20 块/节点提到 21 块/节点。

## 7. 顺带核实的两点

* 各档位**共用同一个打包器** `p2m_pack_tight23.py`，且 ext2/ext3/ext4/ext6 的模板
  都把 `pairs`/`seg` 替换成同一套 **15-bit** 编码 —— 所以块数据编码与档位无关，
  换模板只换 PR 池 / fOK / 阶乘层。这也意味着 ext2/ext3 的证明体同样可以 import
  共享定义 `RSFrame_lib`（最宽档的阶梯是各档位的超集），类型上兼容。
* 抓取 GitHub 时 `git fetch` 报 `gnutls_handshake() failed`：是 HTTP/2 的 TLS
  握手问题，加 `-c http.version=HTTP/1.1` 即可。
