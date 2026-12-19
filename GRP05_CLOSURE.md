# grp05（part_3 战区）收官报告 + 宽池/定义导入复用说明

生成时间：2026-12-19。状态：**战区已收官**（父节点 Proved）。

## 1. 收官证据

| 层级 | 数量 | 状态 |
|---|---|---|
| 父节点 grp05（tid bb403646-228d-5a3c-9c0c-6a37a77cc3c4） | 1 | **Proved**，submission f4b6922f-99a8-4f54-a422-d012985394d2 ACCEPTED |
| link（s01b..s80b，每个 link 覆盖 25 个 chunk） | 80 | **全部 Proved** |
| chunk / 半 chunk 节点 | 抽样 40 个随机 chunk | 全部 Proved |

父节点的证明是**真实归约**：导入 80 个 link 定理（import Theorems.Thm_..._grp05_s01b .. s80b），
再按 b 做平衡二分派发到对应 link；每个 link 的证明同样是导入 25 个 chunk 定理后
用嵌套 by_cases 定位区间 —— 平台全部 ACCEPTED（不是 sketch）。

覆盖洞的收口方式：出洞的 8 个 chunk 拆成两个 10 块半节点（split_chunks_grp05.json：
14 / 82 / 504 / 592 / 684 / 720 / 1066 / 1150），link 的 decomposition 换成半节点，
半节点用 ext4/ext5 宽池模板证完。

## 2. 已发布的框架定义（平台 Definition，可直接 import）

| 定义名 | definition_id | 素数池 | fOK 上限 | 用途 |
|---|---|---|---|---|
| RSFrame_grp14_lib_v2 | 7543e4aa-b500-5f9b-a0ba-fc6b03d99276 | 77383# | 5988283455 | ext4（grp05 半节点在用） |
| RSFrame_grp05_lib_v1 | b72ec50a-1493-5e9a-8321-6efe42b4c121 | 81000# | 6561162000 | ext5 |
| RSFrame_grp05_lib_v2 | be0b37ec-22d0-5d29-83cf-a95a48bfad9d | 124200# | 15425888400 | ext6（池最大的一档，修好 PR 字面量后发布） |

用法（证明体只留参数，框架整份从平台 import）：

    import Definitions.Def_RSFrame_grp14_lib_v2

证明体里只放 namespace RSData 的证书数据 + theorem solution，
省掉 50+ KB 框架 —— 这是「20 块宽池」能塞进平台 1 MB 上限的关键。
grp16 测试节点 ce6544df-dd17-5427-b94a-85308b2c89a2（20 块 + ext4 + import）
已 ACCEPTED/Proved。

## 3. 这一轮修掉的三个真 bug

**(a) ext6 模板的 PR 字面量被写坏 —— 平台报 allg PR 1 124199 20 = true 为 false 的真正原因。**
p2m_mk_tpl_ext6.py 先把 PR 字面量换掉，随后又用 str.replace 把 80999（POOL_N）
全局换成 124199；而新的 PR 十六进制串里**恰好含 80999**，于是 PR 被就地改坏
（只被 2、3 整除）。修法：先把 PR 换成占位符，改完常量再填回去。
现在 ext2..ext6 五个模板的 PR 都逐字等于对应素数连乘，且区间内每个 i 与 PR 都不互素。

**(b) 宽池开关从来没生效。**
p2m_block_cover_fast.py 里 import p2m_gen_fast as p2m_gen，
但真正生成证书的 p2m_gen_fast._make_cert 读的是 **p2m_gen 模块**的常量
（_g.F_LIMIT / _g.R_LIMIT / _g.PS_F_LIMIT / _g.NPS_LIMIT / _g.E_LIMIT / _g.WITNESSES）。
原来的宽池上限与紧凑约束全都设到了 fast 模块上，于是 ext4/ext5 的宽池形同虚设
（照旧按 1.0e9 的窄池生成证书，在覆盖洞上失败）。现在两个模块都设。

**(c) 生成器与打包器的约束不一致。**
打包器 p2m_pack_tight23.py 要求 len(ps) <= 3、f <= 32767、e <= 15、R <= 2^23-1，
而生成器之前用的是宽口径（<= 7 / 2^23-1 / <= 31 / 2^24-1），
会吐出打包阶段直接 assert 失败的证书。现在生成器约束与打包器逐条对齐。

## 4. CI 接线（改造已进流水线）

- p2m_dispatch.py：新增**宽池映射** wide_map_<grp>.json，
  key = plan key（如 grp05_k1066b），值 = {nb, fok, emit, import_fw}；
  映射到的 chunk 派工时带上宽池参数与定义名，并且**旧的窄池失败次数不再计入**
  （失败原因已经变了）。拆块登记表也支持每条自带 fok/emit/import_fw。
- p2m_chunk_pipeline_fast.py：P2M_IMPORT_FW（env 或 plan 的 import_fw）
  传给发射器的 P2M_IMPORT_FRAMEWORK；宽池模板（ext4/5/6）不再回退到 ext3。
- emit_cover20_tight_ext4.py：P2M_IMPORT_FRAMEWORK 非空时，证明体只写
  import Definitions.Def_<name> + RSData 数据，不再内联框架。
- .github/workflows/sweep-grp05.yml：chunk job 增加 P2M_IMPORT_FW 透传（matrix.import_fw）。
- verify_sol.py：支持用环境变量覆盖 fOK 上限 / 素数池上界 / PR 层起点
  （定义导入模式下源码里探测不到这些字面量）；对照表见 p2m_tpl_params.py。

## 5. 给下一个战区的用法

1. 洞的定位：跑宽池（P2M_EXT_FOK）+ 宽池模板看还差多少 fr，
   再决定是升级档位（ext4 -> ext5 -> ext6）还是拆成 10 块半节点。
2. 档位与池必须同步：换更大的素数池就要加一级阶乘层（阈值 > POOL_MAX），
   否则会出现 gcd 盲区（具体是 278!/284!/337!/352! 这些层）。
3. 20 块宽池的证明体必须走「定义导入」：框架 54 KB 不内联才塞得进 1 MB。
4. 收官判据仍是**父节点 Proved**；p2m_rechain.py 里已有父节点 Proved 就停的护栏。

## 6. grp14

.github/workflows/sweep-grp14.yml 已在远端删除，仓库里没有任何 grp14 的活跃 run ——
「终止 grp14 全部任务」这一条自然满足，无需再取消任何 job；产能已全部由 grp05 链占用，
grp05 收官后释放。
