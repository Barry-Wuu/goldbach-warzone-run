# 共享框架定义 RSFrame_lib（唯一一份）

平台侧只保留**一份** RSFrame 框架定义，所有战区的证明体都 import 它。

    definition_name : RSFrame_lib
    definition_id   : bf8ab1f1-0159-59b0-a621-bf696b9b2f3b
    素数池          : 124200#（PR = 1..124200 的素数连乘，44 657 hex chars）
    fOK 上限        : 15425888400 = 124201^2 - 1
    层级            : 2! / 8! / 80! / 177! / 205! / 278! / 337! / 352! / PR
    源码            : p2m_tpl_ext6.lean（486 105 B）里的框架部分

## 为什么可以只有一份

**定义不进证明体的 1 MB 预算。** 内联框架要占 50+ KB，import 则一行搞定，
所以「池最大的一档」对所有战区都是最优解 —— 没有理由再按 grp 分别发一份。

    20 块 + ext4 数据：内联 1 055 166 B（超限 6 590 B）
                        import RSFrame_lib 1 001 388 B（合规）

**最宽的层级是其它档位的超集。** 层级只影响「某个 f 与该层阶乘池是否互素」，
规范层级在 278! 与 PR 之间多插了 337!/352! 两层，但这两层只在 f >= 77841 时才生效，
而那个区间的 f 必然是大于 352 的素数 —— 因此 ext2/ext3/ext4/ext5 各自生成的证书
在 RSFrame_lib 下同样成立。换档位只是换「允许的 fr 上限」，不是换一套语义。

**换池必须加层。** 素数池从 114031 扩到 124200 时，要加一层 352!（阈值 124609
= 353^2 > 124200），否则落在 (337, 352] 的素数 fr 会在 gcd 检查上被误判；
这正是 p2m_mk_tpl_ext6.py 里插入 352! 分支的原因。

## 用法

证明体（发射器 emit_cover20_tight_ext*.py 默认就是这条路径）：

    import Definitions.Def_RSFrame_lib

    namespace RSData
    def D0 : List Nat := [0x...]
    theorem S0 : RSFrame.seg ... = true := by decide +kernel
    ...
    end RSData

    theorem solution (b : Nat) ... := by
      exact RSFrame.block_of_cov ... RSData.cov b hb hlo hhi

想继续内联框架（旧做法，占 50+ KB）：把 P2M_IMPORT_FRAMEWORK 设成 inline。

## 重新生成

    python p2m_mk_tpl_ext6.py            # p2m_tpl_ext5.lean -> p2m_tpl_ext6.lean
    # 然后把模板里的框架部分（strip 注释、截到 end RSFrame、替换 pairs/seg、
    # 加 set_option）作为 definition_name=RSFrame_lib 发布

生成器里有一条硬约束：**先把 PR 字面量换成占位符**，改完所有十进制常量再填回去。
否则新 PR 的十六进制串里含旧常量（如 80999）时会被 str.replace 就地改坏，
平台会报 allg PR 1 124199 20 = true 为 false（2026-12-19 实测）。

## 历史定义（已被取代，不再新增引用）

| 定义名 | definition_id | 池 / fOK | 状态 |
|---|---|---|---|
| RSFrame_grp14_lib_v2 | 7543e4aa-b500-5f9b-a0ba-fc6b03d99276 | 77383# / 5988283455 | 已被 RSFrame_lib 取代 |
| RSFrame_grp05_lib_v1 | b72ec50a-1493-5e9a-8321-6efe42b4c121 | 81000# / 6561162000 | 已被取代 |
| RSFrame_grp05_lib_v2 | be0b37ec-22d0-5d29-83cf-a95a48bfad9d | 124200# / 15425888400 | 已被取代（层级少一档 337!） |

平台没有提供定义作废接口（POST /definitions/<id>/deprecate 返回 404），
所以旧定义保留在列表里，但**新证明体一律 import RSFrame_lib**。
