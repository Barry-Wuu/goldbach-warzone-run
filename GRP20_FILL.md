# 20 个百万块战区 -> 25 grp 补全（2026-12-21）

## 做了什么

把 chunk_5 / chunk_6 家族里最后 20 个「百万块战区」（part 层节点）各拆成
25 个连续 grp 子节点（每个 40 000 块），并各投一份 **part -> 25 grp** 的归约
sketch（25 路平衡 `rcases Nat.lt_or_ge` 二分派发）。

* chunk_5：`..._chunk_5_part_5_sub_290` .. `sub_299`（块区间 [290M, 300M)）
* chunk_6：`..._chunk_6_part_5_sub_340` .. `sub_349`（块区间 [340M, 350M)）

合计 **500 个新 grp 节点** + 20 份归约 sketch。

## 平台风格：两种写法都能用（实测）

平台上这批父节点的陈述写法不统一：

| 家族 | hlo | hhi | 正文 |
|---|---|---|---|
| chunk_5 | `Nat.le 290000000 b` | `Nat.lt b 291000000` | `forall` / `Exists (fun p => ...)` |
| chunk_6 | `LE.le 340000000 b` | `b < 341000000` | `forall` / `exists (p : Nat)` |

为此专门发了一个试验节点 `MCodeTest.style_bridge`
（tid `2a8ea73a-cf29-5d69-bdca-51c9441565a0`，submission
`47ac190d-5c0f-4600-9e35-a7c01db96bed`，**ACCEPTED**），同时验证了两件事：

1. **omega 可以在 `Nat.le` 与 `<=`、`Nat.lt` 与 `<` 之间自由互转**
   （四个方向都证出来了）；
2. **解法里 `theorem solution` 的陈述写法与 problem 的 `formal_statement`
   不一致也接受**（试验里命题用 `Nat.le` 风格、解法用普通 `<=` 风格，仍 ACCEPTED）。

因此本轮统一用**普通 `<=` 风格**建 grp、生成 sketch，两种族都能套用。

## 过程中修掉的一个真 bug

`p2m_fill_grps.py` 里两处字符串拼接 + `%` 格式化：

```python
L.append('/-! ... ' + BT + '%s' + BT + ' (blocks [%d, %d)) ...' '... text ...' % (part_full, part_lo, part_hi))
```

Python 里 `%` 的优先级**高于** `+`，相邻字面量的隐式拼接只发生在最后一段，
于是 `%d` 只作用于最后一段、参数错位 -> `TypeError: %d format: a real number
is required, not str`。已改成整体加括号再格式化（`p2m_fill_grps.py` 的
`make_sketch` 与 `submit_sketch` 各一处）。

## 脚本

* `p2m_fill_grps.py` —— 单个战区补 grp + 投 sketch（幂等；`--part-tid` / `--census`）
* `p2m_fill_grps20.py` —— 本轮批量驱动：建 grp -> 逐个确认 25 个子节点已 PUBLISHED
  -> 投 sketch -> 回查挂树数（`ensure_published` 这一步是必要的，否则
  `import Theorems.Thm_...` 会解析不到而 CE）
* `/workspace/.work/verify20.py` —— 独立核验：25 grp、区间连续、恰好覆盖父区间、
  sketch 已被接受

## 结果（独立核验，全部通过）

| 节点 | 块区间 | grp 数 | sketch | submission |
|---|---|---|---|---|
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_290 | [290000000, 291000000) | 25 | SKETCH_ACCEPTED | `b529e48a-5c06-4bb8-9805-aa6f177eb43d` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_291 | [291000000, 292000000) | 25 | SKETCH_ACCEPTED | `6c4b9178-18d5-4967-b00e-3d6901d38c62` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_292 | [292000000, 293000000) | 25 | SKETCH_ACCEPTED | `27f19c80-8a41-42ad-9fdf-feeb23806b8f` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_293 | [293000000, 294000000) | 25 | SKETCH_ACCEPTED | `e1ab0026-a97c-4a08-8c96-25de8aaade39` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_294 | [294000000, 295000000) | 25 | SKETCH_ACCEPTED | `b8e6f99c-9fe6-4da3-8275-34fab4eb2525` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_295 | [295000000, 296000000) | 25 | SKETCH_ACCEPTED | `0742c0e9-ebb0-4f83-83f6-6ad42a285d22` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_296 | [296000000, 297000000) | 25 | SKETCH_ACCEPTED | `349e6964-de4c-4b64-b691-ee84d8200f7d` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_297 | [297000000, 298000000) | 25 | SKETCH_ACCEPTED | `7d53b766-9a4b-45ef-8f96-a675cc821e52` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_298 | [298000000, 299000000) | 25 | SKETCH_ACCEPTED | `233327ef-ba33-4954-838d-37c44c7ca73c` |
| segmented_sieve_block_witnesses_chunk_5_part_5_sub_299 | [299000000, 300000000) | 25 | SKETCH_ACCEPTED | `bd2d0220-ec49-4c5e-888d-f486b45f07b9` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_340 | [340000000, 341000000) | 25 | SKETCH_ACCEPTED | `77a5678f-0916-42c8-b8be-f6b16b2c70e0` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_341 | [341000000, 342000000) | 25 | SKETCH_ACCEPTED | `efd4d900-2e98-432c-946c-a8dd68ee2727` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_342 | [342000000, 343000000) | 25 | SKETCH_ACCEPTED | `b8ac026a-a30d-4831-b4a9-94a3b2677578` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_343 | [343000000, 344000000) | 25 | SKETCH_ACCEPTED | `c05ec076-5a27-4383-b933-12c0ead872c3` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_344 | [344000000, 345000000) | 25 | SKETCH_ACCEPTED | `06614ee6-0a54-43c5-bb6b-4c8e88923f32` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_345 | [345000000, 346000000) | 25 | SKETCH_ACCEPTED | `0c2e7b02-1eb5-41c7-bd2d-1557e7be5e4b` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_346 | [346000000, 347000000) | 25 | SKETCH_ACCEPTED | `ffe99870-be6c-44ed-9780-3244b59d3a2d` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_347 | [347000000, 348000000) | 25 | SKETCH_ACCEPTED | `1ce2fb85-3552-4a97-a07f-b4148b8f07ab` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_348 | [348000000, 349000000) | 25 | SKETCH_ACCEPTED | `2aa1f0ad-503a-4076-8f6f-08f72b9b4f3e` |
| segmented_sieve_block_witnesses_chunk_6_part_5_sub_349 | [349000000, 350000000) | 25 | SKETCH_ACCEPTED | `f82d21ef-d0e3-4f8f-a830-165b61214b3e` |

核验结论：20/20 全部 `grps=25`、`contiguous=True`、`covers=True`、
`sketches_accepted=1`。

## 下一步

grp 层只是骨架（grp 本身还是 Open）。grp 之下按 chunk_1 家族的惯例再拆
**80 个 link**（每个 500 块），link 之下再是 25 个 chunk（每个 20 块）——
真正出证书的是最底层 chunk，link / grp / part 三层都是归约骨架。
