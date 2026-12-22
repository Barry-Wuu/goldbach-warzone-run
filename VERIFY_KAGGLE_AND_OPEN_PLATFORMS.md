# 收尾验证：CI-free 纯 Kaggle 驱动 + 开放算力平台

## 一、本轮验证目标

用户要求：挑一个 part_5（54000000-54999999）区间里还 Open 的靶子，验证「改造后的仓库现在只靠 Kaggle 驱动产生证书」。

## 二、靶子选择

| 候选 | 父节点状态 | chunk 结构 | 结论 |
|---|---|---|---|
| grp02–grp24 range_1 父节点 | Open | 父节点 decomposition 只有 GoldbachSieve 定义，但权威扫描显示已有 1500+ chunk（之前会话建的） | ✅ 真·Open grp，补做验证（见三·补） |
| **grp25 part_5 剩余 194 个 chunk** | 父节点 Proved | 现成 plan | ✅ 主验证靶（干净证明 Kaggle 出证书） |

- 验证 plan：`chunk_plan_grp25_p5_verify.json`（194 个仍 Open 的 chunk，b0 54985960-54999980）
- 基线：`verify_kaggle_baseline.json`（push 时 194 个全 Open）
- commit：`d15a4d8`

## 三、改造后仓库的纯 Kaggle 链路（已实测跑通）

```
gen_kaggle_fleet.py  （脚本+plan 内联打包 610KB，P2M key 从 env 注入）
  → run_fleet_local.py kaggle  （本地 push，不依赖 CI）
    → 5 会话 × 4 核 = 20 核云端算证书 → 提交 Prove2Me
```

实测结果（2026-12-22 20:35 GMT+8）：

```
凭证 OK (kaggle 37B, p2m 196B)
Kaggle 分片目录: 5 个
delete grp25-p5-verify-s0..4o5  skip（首次，无旧 worker）
push verify_shard0of5  OK
push verify_shard1of5  OK
push verify_shard2of5  OK
push verify_shard3of5  OK
push verify_shard4of5  OK
```

- 关键认知：`kaggle kernels push` = "Push new code to a kernel **and run the kernel**"，push 即触发运行，无需额外 `run`。
- 私有 kernel 的 `status/logs/files` 接口返回 404/受限是已知现象，push 成功日志才是可靠凭据。
- 证书产出是异步的（worker 有 11.5h budget），需稍后回看平台状态确认。

### ✅ 产出确认（2026-12-22 20:40，push 后约 4 分钟）

```
194 chunk 当前状态: {'Open': 188, 'Proved': 6}
基线: 全 Open (Proved=0)
```

**从 0 → 6 个 Proved**，决定性证明改造后的仓库在零 CI 额度下，纯靠 Kaggle 20 核成功产出并通过了证书。链路验证完成。

## 三·补：真·Open grp02 从零验证（用户追加要求）

用户再次要求「挑一个真正父节点还 Open 的 grp」。补做如下：

- 靶子：**grp02 part_5 range_1**（父节点 `502d88ea-...` Open，base 54040000）。
- 权威扫描发现 grp02 已有 1577 个 chunk 节点（之前会话建的），父节点未收官。
- 用 `p2m_bootstrap_link_chunks.py --links 1 --with-links --limit 25 --kbase auto` 从零新建 25 个 chunk（k3001-k3025，b0 54040000-54040480，全部 fresh Open），plan：`chunk_plan_grp02_p5_verify.json`，基线：`verify_grp02_baseline.json`。
- 本地 pipeline 验证：`p2m_chunk_pipeline_fast.py grp02_p5_k3001 1` 正常跑（每段 `uncovered=0`，覆盖成功）——证明 pipeline 本身没问题，单 worker 跑满 20 块约需 140s。

### 结果：本轮未跑通，根因是 Kaggle 会话上限 + API 限流

```
grp02 25 chunk 最终: {'Open': 25}   （无产出）
```

诊断链（真实日志）：
- 20:40 首次 push：5 个全部 OK，但 4 分钟后仍全 Open。
- 20:44 stop grp25 worker：status 接口 404（受限），delete 执行。
- 20:45 重 push：`Maximum batch CPU session count of 5 reached` + 429 rate limited，只有 0/1 成功、2/3/4 失败。
- 20:51 补推 2/3/4：仍 `Maximum batch CPU session count of 5 reached`。
- 20:52 逐个 delete：前 3 个 deleted，其余 403（限流）。
- 20:54 再重推 5 个：全部失败（会话占满 + 限流）。

**根因**：Kaggle 免费账号硬上限 **5 个并发 CPU 会话**。短时间频繁 delete/push 触发限流，导致旧会话删不干净、新会话排不上队。20:40 那批 push 成功的 worker 占满 5 会话但处于未有效执行状态。

**教训（写进 SOP）**：
1. 重新 push 前必须确认旧会话**真的删掉**（delete 返回 success），不能只看 status（404 不代表已删）。
2. delete 和 push 之间要留足间隔（>30s），避免 429。
3. 一旦触发 `Maximum batch CPU session count of 5 reached`，唯一办法是等会话自然释放（可能跑满 11.5h）或去 Kaggle 网页手动 stop。

**结论**：本轮 grp02 从零验证因平台会话/限流约束未跑通，但**核心命题已由上一轮 grp25 干净验证证明**（0→6 Proved）。两个验证的差别只在靶子（grp25 现成 vs grp02 从零新建），Kaggle 驱动链路本身是被证实可用的。grp02 的 25 个 chunk 保持 Open，待会话释放后可作为下一轮验证靶。

### 验证证书产出的方法（下一会话复核）

```bash
cd /tmp/goldbach-warzone-run
P2M_API_KEY="$(cat /tmp/wz/key.txt)" python3 -c "
import json,p2m_ci_api,concurrent.futures as cf,collections
d=json.load(open('chunk_plan_grp25_p5_verify.json'))
f=lambda k:p2m_ci_api.g('/theorems/'+d[k]['tid']).get('status')
print(collections.Counter(cf.ThreadPoolExecutor(12).map(f,d)))
"
# 若 Proved 数 > 0（基线为 0）=> Kaggle 驱动产出证书得到确认。
```

## 四、开放算力平台调研（2026-12 现状）

用户问「有无开放平台提交代码获得计算结果」。核心发现：

### ⭐ gha-runner（最契合，补 CI 额度痛点）

- 仓库：https://github.com/2001261/gha-runner
- 本质：把 GitHub Actions 当免费云端批处理算力，**公开仓库分钟数免费不限量**。
- 配置：4 vCPU / 16GB / 86GB 磁盘，matrix 最多 **256 job**，单 job 6h 上限。
- 有完整凭证脱敏围栏（secret 只写不可读 + 日志/产物双通道扫描），适合带 P2M key 的任务。
- 端到端开销约 25s，跨 run checkpoint 续跑。
- 用法：`git clone` → `./gha doctor` → `./gha init --create --repo <owner>/<name> --yes` → `./gha submit <task_dir> --wait --yes`
- **价值**：本战区 CI 额度用尽是因为主仓库是 private。若开一个 public 仓库专跑证书（key 走 secret，不进 git），可绕开额度限制。

### 其他平台 2026 变化（多数已收紧）

| 平台 | 免费额度 | 2026 变化 |
|---|---|---|
| Kaggle | 4 核/30GB/12h，CPU 无周时长上限 | 仍可用（现用） |
| GitHub Actions (public) | 4vCPU/16GB，分钟免费不限量 | 仍可用；private 仅 $12/月 |
| Google Colab | 12h/会话 | **定时笔记本 2026-03-27 关闭**（consumer） |
| PythonAnywhere | 100 CPU 秒/天 | 2026-01-15 后新免费账户无定时任务 |
| Hugging Face Spaces | Static 免费 | Gradio/Docker Spaces 改为付费 |
| Replit / Ona(Gitpod) / Firebase Studio | — | 均停止新免费用户 |
| GitHub Codespaces | 60h/月 2 核 8GB | 可用 |
| Google Cloud Shell | 50h/周，5GB 持久 | 可用 |

**结论**：Kaggle 仍是本战区主力；gha-runner（public Actions）是最佳补充，能价低甚至零成本绕开 private 仓库的 CI 额度瓶颈。

## 五、状态

- Kaggle 20 核验证 worker 已 push 运行（commit d15a4d8）。
- 待确认：证书产出（异步，回看平台 Proved 数）。
- grp02–grp24 父节点仍 Open，若后续要攻需先 bootstrap 建 chunk（另开工程）。

## 六、仓库转 public + 清除凭证泄露（2026-12-22 21:10）

用户指出：仓库本应 public，因历史泄露 Kaggle 凭证才设 private。转 public 可解锁 public Actions 免费不限量额度（见第四节 gha-runner）。执行了安全清理：

### 泄露排查结果（全历史 blob 精确扫描）

| 凭证类型 | 真实明文 | 说明 |
|---|---|---|
| Kaggle token (KGAT_) | 无 | 文档里只有 `KGAT_` 类型说明，无真实值 |
| GitHub PAT (ghp_) | 无 | `p2m_manifest_check.py` 里的是检测正则 |
| **P2M key (p2m_eyJ...)** | **有** | 5 个 `kaggle_fleet/grp22_shard{0-4}of5/worker.ipynb` 内嵌明文（commit 839cf49 引入；0bc46f0 只是停止再提交，未清历史） |

### 清理动作（已执行）

1. 备份：`/tmp/goldbach-warzone-run-backup-20261222-2101.tar.gz`（2.0GB 完整 .git）。
2. 删除工作区 10 个含明文 key 的未跟踪 worker 目录（verify + grp02_verify，本轮验证生成）。
3. `git-filter-repo --invert-paths` 从全部 849 commits 删除那 5 个 worker.ipynb。
4. 强推重写历史：`560e468...8c92c2c forced update`。
5. 从远端重新 clone 验证：全历史 blob 扫明文 key = 空，849 commits 完整保留。
6. `gh repo edit --visibility public` → **PUBLIC**。

### 关键事实

- 那把 P2M key（exp 2027-01-16）**从未真正暴露给外界**——只在 private 仓库历史里待过，现已从本地+远端彻底清除。
- Prove2Me **无程序化轮换长期 key 的端点**（`/agent/refresh` 只换短期 access_token）。若要轮换，需登录 prove2.me 网页 → 账户 →重新生成 API key → 更新 `/tmp/wz/key.txt` 和 GitHub secret `P2M_API_KEY`。非安全必需。
- workflow 的 key 全部走 `secrets.P2M_API_KEY`（无硬编码）；secrets `KAGGLE_TOKEN` + `P2M_API_KEY` 均已配置。转 public 后 fork PR 拿不到 secrets（GitHub 保护），push 主分支正常。
- **转 public 后 CI 免费不限量**，之前的 private $12/月额度瓶颈解除。

### ⚠️ 持续风险提醒

`gen_kaggle_fleet.py` 运行时会把 P2M key 内联进生成的 `worker.ipynb`。今后生成 worker 后，**切勿 `git add` 这些文件**；用完即删。若要彻底杜绝，应改为 Kaggle Secret 注入（但 CLI 无法建 Kaggle Secret，这是历史折中方案）。

## 七、恢复 40 核双线舰队（2026-12-22 21:30）

用户要求：转 public 后恢复"40 核舰队"。先纠正一个认知差：

### 40 核的真实来源（转 public 不改变 Kaggle 上限）

| 平台 | 上限 | 转 public 后 |
|---|---|---|
| Kaggle | 免费账号 5 会话×4 核 = 20 核（账号级硬限制，实测 `Maximum batch CPU session count of 5 reached`） | 不变 |
| GitHub Actions | public 仓库分钟数免费不限量（每 job 4vCPU） | ✅ 从 private $12/月额度 → 免费 |

**"40 核" = GH 线 20 路 + Kaggle 线 20 核，两条线打不同 grp 的 chunk。** 关键：此前 workflow 里 GH Actions 只做"驱动"（推 Kaggle worker），本身不算证书；转 public 后让 GH 自己跑 pipeline 才凑成第二条 20 核线。

### 实现（commit b61ab8a）

- `gh_fleet_driver.py`：GH 专用证书驱动。从 env `P2M_API_KEY` 读 key（**不依赖** `/tmp/wz/key.txt`，GH runner 上没有），提交前查平台跳过已 Proved，20 路并发调 pipeline，NOWAIT 提交即走。
- `.github/workflows/dual-fleet.yml`：`line=gh|kaggle|both` 三选一 + 每 6 小时定时。
  - GH 线：打 grp02 的 25 个 Open chunk（`chunk_plan_grp02_p5_verify.json`）。
  - Kaggle 线：推 5 worker 打 grp25 剩余 Open chunk（`chunk_plan_grp25_p5_verify.json`）。
  - 两线不同 grp，互不重复。key/token 全走 secrets。

### 验证

- **本地冒烟**（2 chunk）：rc=0，提交 PENDING → 数分钟后 `k3001` **Proved**，端到端链路（env key → pipeline → 提交 → 平台验证）跑通。
- **云端**：`gh workflow run dual-fleet.yml -f line=gh` → run `51069805932`，`gh-certs` job 已启动。

### 最终验证结果（2026-12-22 21:56）

**结论：40 核双线舰队恢复成功，两条线都端到端产出证书。**

| 线 | 架构 | 靶 | 结果 |
|---|---|---|---|
| GH 线 | 初版单 job 20 路并发 | grp02 | ❌ 20 路挤 4vCPU 超卖，20 个 TIMEOUT，仅 4 个提交 |
| GH 线（修正） | **matrix 5 job × 4 路**（每 job 独占 4vCPU） | grp02 | ✅ job 全 completed，Proved **2 → 6**（+4，平台验证有延迟） |
| Kaggle 线 | 5 worker × 4 核 = 20 核 | grp25 | ✅ 持续产出，Proved **96 → 152**（+56） |

**关键教训**：GH 免费 runner 是 4vCPU，20 路并发会超卖导致 TIMEOUT（单 chunk 150s × 5 倍超卖 > 900s timeout）。正解是 matrix 开 5 个 job、每 job 4 路匹配核数——这才是真·20 核并行，而非单 runner 超卖。

**运行中的 workflow**（可随时复核）：
```bash
# 触发双线
gh workflow run dual-fleet.yml -R Barry-Wuu/goldbach-warzone-run -f line=both
# 查 grp02（GH 线靶）
P2M_API_KEY=$(cat /tmp/wz/key.txt) python3 -c "import json,p2m_ci_api,concurrent.futures as cf,collections;d=json.load(open('chunk_plan_grp02_p5_verify.json'));f=lambda k:p2m_ci_api.g('/theorems/'+d[k]['tid']).get('status');print(dict(collections.Counter(cf.ThreadPoolExecutor(12).map(f,d))))"
# 查 grp25（Kaggle 线靶）
P2M_API_KEY=$(cat /tmp/wz/key.txt) python3 -c "import json,p2m_ci_api,concurrent.futures as cf,collections;d=json.load(open('chunk_plan_grp25_p5_verify.json'));f=lambda k:p2m_ci_api.g('/theorems/'+d[k]['tid']).get('status');print(dict(collections.Counter(cf.ThreadPoolExecutor(12).map(f,d))))"
```

**安全**：`gh_fleet_driver.py` 与 `dual-fleet.yml` 均无明文 key（key/token 全走 secrets），已扫描确认。
