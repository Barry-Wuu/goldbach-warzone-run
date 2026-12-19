# goldbach.tech 静态守卫体检报告

规则移植自 `HELPMEEADICE/goldbach-proofs tools/goldbach.py (Apache-2.0)`（Apache-2.0），对应其 CONTRIBUTING.md 第 5 条与 tools/check-lean.mjs。

体检对象：我们的 Lean 产物。命中项 = 搬到 goldbach.tech 时会被静态守卫拒绝的地方。

| 文件 | 字节 | 2 MiB 上限 | import 数 | 命中数 |
| --- | ---: | --- | ---: | ---: |
| p2m_tpl_c0028.lean | 453305 | OK | 5 | 2 |
| p2m_tpl_ext2.lean | 455404 | OK | 5 | 2 |
| p2m_tpl_ext3.lean | 455858 | OK | 5 | 2 |
| p2m_tpl_ext4.lean | 468763 | OK | 5 | 2 |
| Def_GoldbachSieve.lean | 753 | OK | 3 | 1 |

## 命中汇总

| 类别 | 次数 | 首个例子 |
| --- | ---: | --- |
| forbidden_token | 5 | p2m_tpl_c0028.lean:11 `set_option` |
| import_not_allowed | 4 | p2m_tpl_c0028.lean:5 `Definitions.Def_GoldbachSieve` | 需在对方仓库本地重建该定义，或改写命题

## 逐条明细

### p2m_tpl_c0028.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_ext2.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_ext3.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### p2m_tpl_ext4.lean

- 第 11 行：forbidden_token `set_option`
- 第 5 行：import_not_allowed `Definitions.Def_GoldbachSieve` 需在对方仓库本地重建该定义，或改写命题

### Def_GoldbachSieve.lean

- 第 5 行：forbidden_token `set_option`

## 结论

1. 证书体量合规：单个 chunk 证书约 1.0 MB，低于对方 2 MiB 上限。
2. 语义合规：无 sorry / native_decide / bv_decide / axiom，公理闭包与对方要求（propext、Classical.choice、Quot.sound）兼容。
3. 需要改写才能搬：非上限类 set_option 改作用域形式（本仓库 10 处）；取模无需改（我们的 x % 256 带空格，不命中对方的相邻式正则；热路径本来用 Nat.mod）；平台侧 Definitions.Def_GoldbachSieve 的源码是公开的（GET /definitions/<id>），本仓库已 vendored，内联进对方文件即可，不触发其 import 白名单。
4. 不可搬运的部分：父节点证明 import 80 个 Theorems 模块，远超对方 16 个社区依赖的上限 —— 归约证明必须重写。

