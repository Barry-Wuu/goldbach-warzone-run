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

## 6. 回灌结果（2026-12-21 已落地并推送）

统一到新发射器 `emit_cover20_tight_idx.py`，ext2/ext3/ext4/ext5/ext6 变成薄包装
（各自只设 P2M_TPL / P2M_IMPORT_FRAMEWORK，调用同一个实现）。

| 档位 | 旧式字节 | 新式字节 | 省 |
|---|---|---|---|
| ext2 | 1 038 270 | 1 002 603（inline）/ 963 770（import） | 35 667 / 74 500 |
| ext3 | 1 040 209 | 1 004 542（inline）/ 963 770（import） | 35 667 / 76 439 |
| ext4 | 965 470 | 963 770 | 1 700 |
| ext5 | 965 470 | 963 770 | 1 700 |
| ext6 | 965 470 | 963 770 | 1 700 |

（ext2/ext3 的 35 667 B 来自 blockOK 复用式；1 700 B 来自索引式分派。
inline 与 import 两种形态都在：P2M_IMPORT_FRAMEWORK=inline 可回退。）

**关键发现：走共享定义 RSFrame_lib 之后，五个档位发出的证明体逐字节相同**
（md5 f47fcab5e966bedde8e55df531897626）——因为块数据与档位无关（同一个打包器
p2m_pack_tight23.py + 同一套 15-bit seg 编码），档位只体现在「阶梯能覆盖哪些块」，
而 RSFrame_lib 是最宽阶梯。于是**一次平台验证覆盖全部档位**。

平台验证：试验节点 MCodeTest.idx_probe（tid c9a0bc72-0902-5b09-ba6c-09b5cdf87a24），
submission 65eeb84f-7f19-4b8b-952d-99d7ca50cd60 -> **ACCEPTED**。

**下一步（块密度）**：import 形态 20 块 = 963 770 B，每块边际 48 534 B，
21 块 = 1 012 304 B <= 1 048 576 **合规**（22 块超 12 262 B）。
把 CI 的每 chunk 块数从 20 提到 21 就是 +5% 密度（会改变 chunk 的块区间映射，
需连 plan 一起改）。

## 7. 顺带核实的两点

* 各档位**共用同一个打包器** `p2m_pack_tight23.py`，且 ext2/ext3/ext4/ext6 的模板
  都把 `pairs`/`seg` 替换成同一套 **15-bit** 编码 —— 所以块数据编码与档位无关，
  换模板只换 PR 池 / fOK / 阶乘层。这也意味着 ext2/ext3 的证明体同样可以 import
  共享定义 `RSFrame_lib`（最宽档的阶梯是各档位的超集），类型上兼容。
* 抓取 GitHub 时 `git fetch` 报 `gnutls_handshake() failed`：是 HTTP/2 的 TLS
  握手问题，加 `-c http.version=HTTP/1.1` 即可。

## 8. 这一轮踩到的四个坑（都是真错，改前必看）

1. **巨型 decide 会把平台 REPL 拖爆**：把 20 块合进**一条**
   `theorem allOK : ... := by decide +kernel`（一条 goal 里做 20 次重活）
   -> 平台报 `ERROR Failed to parse REPL output`（stdout/stderr 全空），
   不是 Lean 报错。改成「20 条轻量 B{i} + interval_cases 展开」就 ACCEPTED。
2. **import 必须排在文件最前**：`import Mathlib.Tactic.IntervalCases` 写在
   set_option 之后 -> `invalid 'import' command, it must be used in the beginning
   of the file`。
3. **`blockOK` 属于 RSData，不在框架里**：框架（RSFrame_lib）只给
   seg / finOK / Cov / inv_init / seg_sound / fin_sound / block_of_cov；
   `def blockOK` 得自己写（抄 ext6 的那 3 行）。写错位置 -> Unknown identifier。
4. **omega 不认 List 的成员**：`allOK _ (by omega)` 证不出
   `x ∈ List.range 20`；要用已得的 `hi : x < 20` 配 `simpa` 改写。
   另外 omega **支持** Nat 的 `/` 和 `%`（算术块号定位靠它）。

## 9. 文雅写法：单字母常量 `C := 10^6`

正文里的 `1000000` 全部收敛到一个单字母常量：

```lean
abbrev C : Nat := 10 ^ 6
theorem C_eq  : C = 1000000 := rfl
theorem LO_eq : 52129440 * C = 52129440000000 := by decide
theorem HI_eq : 52129460 * C = 52129460000000 := by decide
```

之后 `blockOK` / `blockOK_cov` / `cov` / `theorem solution` 的陈述一律写 `C`，
例：`RSFrame.seg (b * C) (b * C + peOff) Me (b * C - 8192) 0 d fuel`、
`∀ n, b * C ≤ n → n < b * C + C → …`。

### 为什么不能「换完就完」——omega 的三条硬约束

omega 只认**线性**表达式，所以：

1. `b * C` 对 omega 是「变量 × 不透明原子」= **非线性**，证不出。
   `abbrev` 也不行：elaboration 不保证把中间的 C 展开，omega 看到的仍是常量。
   加 `have hC : C = 1000000` 也不行——omega 只能线性地用它。
   **结论：陈述层用 C，算术层先摊平**（`simp only [C_eq]` / `simpa only [LO_eq]`）。
2. 上下文里**残留** C 形式的旧假设会让 omega 递归爆掉：
   `52129440 * C` 这种非线性乘积留在 context 里 -> `maximum recursion depth has been reached`。
   摊平之后要 `clear hn1 hn2` 把旧假设清掉。
3. 除法的**偏移量必须是字面量**：`(n - 52129440 * 1000000) / 1000000`
   写成「两个字面量相乘」同样会让 omega 递归爆掉，必须写绝对值 52129440000000。
4. `let` 里的 C simp 不会展开（simp 不做 zeta），所以 `let i := (n - LO) / C`
   里的除数对 omega 仍是不透明原子 —— **除数那一处只能留数值**，
   但目标里显式写 C 是可以的（`by simp only [C_eq]; omega`）。

### 平台验证与体积

probe 节点 `MCodeTest.idx_probe`（tid c9a0bc72-0902-5b09-ba6c-09b5cdf87a24），
submission **f2bc8f97-01db-4145-a8ad-23abc9d296d9** -> **ACCEPTED**。

体积：964 090 B（比纯字面量版 963 770 B 多 320 B —— 多出来的正是三条桥接事实
和几行 `simp only [C_eq]`；换来的是陈述层的可读性）。
五个档位依旧逐字节相同（md5 fa64a8893c50824c05ea82a35f8ea3f2）。

## 10. 压缩证明体积：账到底算在哪里

### 体积分解（默认形态：函数式 C + RUN5，20 块，ext6）

| 部分 | 字节 | 占比 |
|---|---|---|
| **per-block hex 数据 `DS`** | **932 236** | **98.8%** |
| per-block Me 掩码 `MES`（RUN5 压过） | 7 203 | 0.8% |
| 框架侧定义与陈述（blockOK / cov / solution） | 2 178 | 0.2% |
| per-block 核验 `B{i}`（20 条） | 1 000 | 0.1% |
| per-block 参数（PEOFFS / FUELS） | 331 | 0.0% |
| import / set_option | 136 | 0.0% |
| **合计** | **943 083** | 100% |

### 各招实测省了多少

| 招 | 效果 | 相对谁 |
|---|---|---|
| blockOK 复用式（ext2/ext3） | -35 667 B | 旧式 S/F 形态 |
| 索引式分派（by_cases 压成一行） | -1 700 B | 上游 ext6 的 blockOK 形态 |
| 函数式 C（`def C n := n * 1000000`） | -330 B | abbrev 常量式（+320 B vs 纯字面量） |
| **RUN5**（Me 尾部 5 游程 -> `run5 k`） | **-20 677 B（2.1%）** | 裸 hex 字面量 |
| 块密度 20 -> 22 块/节点 | **+10%** | 靠 RUN5 省出的空间 |

### 结论：记法层面已经见底

所有「文雅化 / 复用 / 压行」的招加起来只动了 **< 1%** 的体积 ——
因为 **98.8% 是 per-block 的 hex 数据**（每块 46.6 KB 的 Pocklington 记录）。
记法再抠，也换不来第二块。

密度只有两条路：

1. **同画风内挤空间**：RUN5（-2.1%）+ 块数 20 -> 22（+10%）= 每节点多证 2 块。
2. **换画风**：GoldbachBatch（试除法 + wheel，零 Pocklington 记录）实测
   ~9.4 KB/块、102 块/节点，比 RSFrame 的 46.6 KB/块**约 5 倍密度**。
   四亿块的收官只能走这条。

### 平台验证

* 函数式 C（无 RUN5）：submission 997156f0-00e2-4664-9344-91280b4cf9d0 -> ACCEPTED
* 函数式 C + RUN5：submission 08846bff-b438-4282-9f86-cba209fcb73a -> ACCEPTED

RUN5 现在是**默认开启**（`P2M_RUN5=0` 可关）。
注意函数式 C 依赖 `simp only [C]` 把 `C x` 展开成 `x * 1000000` 才能让 omega 线性；
算术层仍需字面量（除法的偏移量必须是字面量，见第 9 节）。
