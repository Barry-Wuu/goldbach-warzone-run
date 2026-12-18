# goldbach.tech 静态守卫体检报告

规则移植自 `HELPMEEADICE/goldbach-proofs tools/goldbach.py (Apache-2.0)`（Apache-2.0），对应其 CONTRIBUTING.md 第 5 条与 tools/check-lean.mjs。

体检对象：我们的 Lean 产物。命中项 = 搬到 goldbach.tech 时会被静态守卫拒绝的地方。

| 文件 | 字节 | 2 MiB 上限 | import 数 | 命中数 |
| --- | ---: | --- | ---: | ---: |
| p2m_sol_chunk_52662080.lean | 1012849 | OK | 5 | 4 |
| p2m_sol_chunk_52677360.lean | 1012746 | OK | 5 | 4 |
| p2m_tpl_c0028.lean | 453305 | OK | 5 | 2 |
| p2m_tpl_ext2.lean | 455404 | OK | 5 | 2 |
| p2m_tpl_ext3.lean | 455858 | OK | 5 | 2 |
| p2m_parent_31e4d07c-de0f-585b-8b79-006d762e1b7d.lean | 23564 | OK | 82 | 81 |
| p2m_parent_5c2dee28-e9e4-5bb8-9e56-02fa764316bb.lean | 23628 | OK | 82 | 81 |
| p2m_parent_grp17.lean | 23564 | OK | 82 | 81 |
| Def_GoldbachSieve.lean | 753 | OK | 3 | 1 |

## 命中汇总

| 类别 | 次数 | 首个例子 |
| --- | ---: | --- |
| forbidden_token | 10 | p2m_sol_chunk_52662080.lean:6 `set_option` |
| import_not_allowed | 248 | p2m_sol_chunk_52662080.lean:5 `Definitions.Def_GoldbachSieve` | 需在对方仓库本地重建该定义，或改写命题

## 逐条明细

### p2m_sol_chunk_52662080.lean

- 第 6 行：forbidden_token `set_option`
- 第 7 行：forbidden_token `set_option`
- 第 8 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_sol_chunk_52677360.lean

- 第 6 行：forbidden_token `set_option`
- 第 7 行：forbidden_token `set_option`
- 第 8 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_c0028.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_ext2.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_ext3.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_parent_31e4d07c-de0f-585b-8b79-006d762e1b7d.lean

- 第 1 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题
- 第 3 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s01` 需在对方仓库本地重建该定义，或改写命题
- 第 4 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s02` 需在对方仓库本地重建该定义，或改写命题
- 第 5 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s03` 需在对方仓库本地重建该定义，或改写命题
- 第 6 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s04` 需在对方仓库本地重建该定义，或改写命题
- 第 7 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s05` 需在对方仓库本地重建该定义，或改写命题
- 第 8 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s06` 需在对方仓库本地重建该定义，或改写命题
- 第 9 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s07` 需在对方仓库本地重建该定义，或改写命题
- 第 10 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s08` 需在对方仓库本地重建该定义，或改写命题
- 第 11 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s09` 需在对方仓库本地重建该定义，或改写命题
- 第 12 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s10` 需在对方仓库本地重建该定义，或改写命题
- 第 13 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s11` 需在对方仓库本地重建该定义，或改写命题
- 第 14 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s12` 需在对方仓库本地重建该定义，或改写命题
- 第 15 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s13` 需在对方仓库本地重建该定义，或改写命题
- 第 16 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s14` 需在对方仓库本地重建该定义，或改写命题
- 第 17 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s15` 需在对方仓库本地重建该定义，或改写命题
- 第 18 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s16` 需在对方仓库本地重建该定义，或改写命题
- 第 19 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s17` 需在对方仓库本地重建该定义，或改写命题
- 第 20 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s18` 需在对方仓库本地重建该定义，或改写命题
- 第 21 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s19` 需在对方仓库本地重建该定义，或改写命题
- 第 22 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s20` 需在对方仓库本地重建该定义，或改写命题
- 第 23 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s21` 需在对方仓库本地重建该定义，或改写命题
- 第 24 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s22` 需在对方仓库本地重建该定义，或改写命题
- 第 25 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s23` 需在对方仓库本地重建该定义，或改写命题
- 第 26 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s24` 需在对方仓库本地重建该定义，或改写命题
- 第 27 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s25` 需在对方仓库本地重建该定义，或改写命题
- 第 28 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s26` 需在对方仓库本地重建该定义，或改写命题
- 第 29 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s27` 需在对方仓库本地重建该定义，或改写命题
- 第 30 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s28` 需在对方仓库本地重建该定义，或改写命题
- 第 31 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s29` 需在对方仓库本地重建该定义，或改写命题
- 第 32 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s30` 需在对方仓库本地重建该定义，或改写命题
- 第 33 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s31` 需在对方仓库本地重建该定义，或改写命题
- 第 34 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s32` 需在对方仓库本地重建该定义，或改写命题
- 第 35 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s33` 需在对方仓库本地重建该定义，或改写命题
- 第 36 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s34` 需在对方仓库本地重建该定义，或改写命题
- 第 37 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s35` 需在对方仓库本地重建该定义，或改写命题
- 第 38 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s36` 需在对方仓库本地重建该定义，或改写命题
- 第 39 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s37` 需在对方仓库本地重建该定义，或改写命题
- 第 40 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s38` 需在对方仓库本地重建该定义，或改写命题
- 第 41 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp21_s39` 需在对方仓库本地重建该定义，或改写命题
- ... 其余 41 处同类命中

### p2m_parent_5c2dee28-e9e4-5bb8-9e56-02fa764316bb.lean

- 第 1 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题
- 第 3 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s01` 需在对方仓库本地重建该定义，或改写命题
- 第 4 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s02b` 需在对方仓库本地重建该定义，或改写命题
- 第 5 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s03` 需在对方仓库本地重建该定义，或改写命题
- 第 6 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s04` 需在对方仓库本地重建该定义，或改写命题
- 第 7 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s05b` 需在对方仓库本地重建该定义，或改写命题
- 第 8 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s06` 需在对方仓库本地重建该定义，或改写命题
- 第 9 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s07` 需在对方仓库本地重建该定义，或改写命题
- 第 10 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s08` 需在对方仓库本地重建该定义，或改写命题
- 第 11 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s09` 需在对方仓库本地重建该定义，或改写命题
- 第 12 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s10` 需在对方仓库本地重建该定义，或改写命题
- 第 13 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s11` 需在对方仓库本地重建该定义，或改写命题
- 第 14 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s12` 需在对方仓库本地重建该定义，或改写命题
- 第 15 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s13` 需在对方仓库本地重建该定义，或改写命题
- 第 16 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s14` 需在对方仓库本地重建该定义，或改写命题
- 第 17 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s15` 需在对方仓库本地重建该定义，或改写命题
- 第 18 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s16` 需在对方仓库本地重建该定义，或改写命题
- 第 19 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s17` 需在对方仓库本地重建该定义，或改写命题
- 第 20 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s18` 需在对方仓库本地重建该定义，或改写命题
- 第 21 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s19` 需在对方仓库本地重建该定义，或改写命题
- 第 22 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s20` 需在对方仓库本地重建该定义，或改写命题
- 第 23 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s21` 需在对方仓库本地重建该定义，或改写命题
- 第 24 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s22` 需在对方仓库本地重建该定义，或改写命题
- 第 25 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s23` 需在对方仓库本地重建该定义，或改写命题
- 第 26 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s24` 需在对方仓库本地重建该定义，或改写命题
- 第 27 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s25` 需在对方仓库本地重建该定义，或改写命题
- 第 28 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s26` 需在对方仓库本地重建该定义，或改写命题
- 第 29 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s27` 需在对方仓库本地重建该定义，或改写命题
- 第 30 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s28` 需在对方仓库本地重建该定义，或改写命题
- 第 31 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s29` 需在对方仓库本地重建该定义，或改写命题
- 第 32 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s30` 需在对方仓库本地重建该定义，或改写命题
- 第 33 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s31` 需在对方仓库本地重建该定义，或改写命题
- 第 34 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s32` 需在对方仓库本地重建该定义，或改写命题
- 第 35 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s33` 需在对方仓库本地重建该定义，或改写命题
- 第 36 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s34` 需在对方仓库本地重建该定义，或改写命题
- 第 37 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s35` 需在对方仓库本地重建该定义，或改写命题
- 第 38 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s36` 需在对方仓库本地重建该定义，或改写命题
- 第 39 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s37` 需在对方仓库本地重建该定义，或改写命题
- 第 40 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s38` 需在对方仓库本地重建该定义，或改写命题
- 第 41 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp03_s39` 需在对方仓库本地重建该定义，或改写命题
- ... 其余 41 处同类命中

### p2m_parent_grp17.lean

- 第 1 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题
- 第 3 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s01` 需在对方仓库本地重建该定义，或改写命题
- 第 4 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s02` 需在对方仓库本地重建该定义，或改写命题
- 第 5 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s03` 需在对方仓库本地重建该定义，或改写命题
- 第 6 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s04` 需在对方仓库本地重建该定义，或改写命题
- 第 7 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s05` 需在对方仓库本地重建该定义，或改写命题
- 第 8 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s06` 需在对方仓库本地重建该定义，或改写命题
- 第 9 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s07` 需在对方仓库本地重建该定义，或改写命题
- 第 10 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s08` 需在对方仓库本地重建该定义，或改写命题
- 第 11 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s09` 需在对方仓库本地重建该定义，或改写命题
- 第 12 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s10` 需在对方仓库本地重建该定义，或改写命题
- 第 13 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s11` 需在对方仓库本地重建该定义，或改写命题
- 第 14 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s12` 需在对方仓库本地重建该定义，或改写命题
- 第 15 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s13` 需在对方仓库本地重建该定义，或改写命题
- 第 16 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s14` 需在对方仓库本地重建该定义，或改写命题
- 第 17 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s15` 需在对方仓库本地重建该定义，或改写命题
- 第 18 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s16` 需在对方仓库本地重建该定义，或改写命题
- 第 19 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s17` 需在对方仓库本地重建该定义，或改写命题
- 第 20 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s18` 需在对方仓库本地重建该定义，或改写命题
- 第 21 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s19` 需在对方仓库本地重建该定义，或改写命题
- 第 22 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s20` 需在对方仓库本地重建该定义，或改写命题
- 第 23 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s21` 需在对方仓库本地重建该定义，或改写命题
- 第 24 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s22` 需在对方仓库本地重建该定义，或改写命题
- 第 25 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s23` 需在对方仓库本地重建该定义，或改写命题
- 第 26 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s24` 需在对方仓库本地重建该定义，或改写命题
- 第 27 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s25` 需在对方仓库本地重建该定义，或改写命题
- 第 28 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s26` 需在对方仓库本地重建该定义，或改写命题
- 第 29 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s27` 需在对方仓库本地重建该定义，或改写命题
- 第 30 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s28` 需在对方仓库本地重建该定义，或改写命题
- 第 31 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s29` 需在对方仓库本地重建该定义，或改写命题
- 第 32 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s30` 需在对方仓库本地重建该定义，或改写命题
- 第 33 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s31` 需在对方仓库本地重建该定义，或改写命题
- 第 34 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s32` 需在对方仓库本地重建该定义，或改写命题
- 第 35 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s33` 需在对方仓库本地重建该定义，或改写命题
- 第 36 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s34` 需在对方仓库本地重建该定义，或改写命题
- 第 37 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s35` 需在对方仓库本地重建该定义，或改写命题
- 第 38 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s36` 需在对方仓库本地重建该定义，或改写命题
- 第 39 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s37` 需在对方仓库本地重建该定义，或改写命题
- 第 40 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s38` 需在对方仓库本地重建该定义，或改写命题
- 第 41 行：import_not_allowed `Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp17_s39` 需在对方仓库本地重建该定义，或改写命题
- ... 其余 41 处同类命中

### Def_GoldbachSieve.lean

- 第 5 行：forbidden_token `set_option`

## 结论

1. 证书体量合规：单个 chunk 证书约 1.0 MB，低于对方 2 MiB 上限。
2. 语义合规：无 sorry / native_decide / bv_decide / axiom，公理闭包与对方要求（propext、Classical.choice、Quot.sound）兼容。
3. 需要改写才能搬：非上限类 set_option 改作用域形式（本仓库 10 处）；取模无需改（我们的 x % 256 带空格，不命中对方的相邻式正则；热路径本来用 Nat.mod）；平台侧 Definitions.Def_GoldbachSieve 的源码是公开的（GET /definitions/<id>），本仓库已 vendored，内联进对方文件即可，不触发其 import 白名单。
4. 不可搬运的部分：父节点证明 import 80 个 Theorems 模块，远超对方 16 个社区依赖的上限 —— 归约证明必须重写。

