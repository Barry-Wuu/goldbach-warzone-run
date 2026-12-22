#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 grp22 part_4 (s70/s76) 的 5 个 Kaggle 分片 worker notebook + kernel-metadata。
基于 kaggle_worker_grp05.ipynb 模板改造：
  - PLAN -> chunk_plan_grp22_s70s76.json
  - P2M key 内嵌（私有 notebook；Kaggle 账号无 Secret，CLI 也建不了）
  - KAGGLE_NSHARD=5，shard 0..4
  - guard 文件改指向 grp22（不存在则自动降级）
"""
import json, os

WD = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WD, 'kaggle_fleet')
# P2M key **只能从环境变量来**（CI: secrets.P2M_API_KEY；本地: export P2M_API_KEY=...）。
# 绝不写进仓库：这份 notebook 会被 kaggle kernels push 上去，
# 而仓库是**公开**的（Barry-Wuu/goldbach-warzone-run）。
import os as _os
P2M_KEY = (_os.environ.get('P2M_API_KEY') or '').strip()
if not P2M_KEY:
    raise SystemExit('P2M_API_KEY 未设置：不要把 key 硬编码进仓库')
PLAN = 'chunk_plan_grp22_s70s76.json'
NSHARD = 5

tpl = json.load(open(os.path.join(WD, 'kaggle_worker_grp05.ipynb')))


def build(shard):
    nb = json.loads(json.dumps(tpl))  # deep copy
    cells = nb['cells']
    # cell0 markdown: 改说明
    cells[0]['source'] = [
        "# Kaggle 云端证书工人 · grp22 part_4 s70/s76（Richstein 分段筛 Goldbach）\n",
        "\n",
        "> 目标：5 会话 × 4 核 = 20 核，分片算 grp22 part_4 两个开 link 的块证书。\n",
        "> s70 = blocks 53874500-53874999，s76 = blocks 53877500-53877999。\n",
        "> 每个 chunk 20 块，提交到 part_4 chunk 节点；全 Proved 后 s70/s76 归约收官。\n",
        "> 由 CI workflow `kaggle-fleet.yml` 负责 push 拉起本会话。\n",
    ]
    # cell1: FILES 里换 plan 名，去掉 grp05 专属文件
    c1 = ''.join(cells[1]['source'])
    c1 = c1.replace("'chunk_plan_grp05.json'", "'%s'" % PLAN)
    c1 = c1.replace("'grp05_open_links.json',\n         ", "")
    c1 = c1.replace("# 可选：grp05 的 sweep 跳过了区块索引刷新（P2M_SKIP_INDEX_REFRESH=1），\n# 该文件可能不存在；区块守卫会自动降级，不阻塞开跑。\nOPTIONAL = ['block_index_grp05.json']",
                    "# 可选：grp22 part_4 新 chunk，无现成区块索引；守卫自动降级。\nOPTIONAL = []")
    cells[1]['source'] = c1.splitlines(keepends=True)
    # cell2: 内嵌 P2M key 兜底
    cells[2]['source'] = [
        "# ===== 2. 读取 P2M_API_KEY（Kaggle Secrets 优先，内嵌兜底）=====\n",
        "import os\n",
        "EMBEDDED_KEY = %r\n" % P2M_KEY,
        "try:\n",
        "    from kaggle_secrets import UserSecretsClient\n",
        "    KEY = UserSecretsClient().get_secret('P2M_API_KEY')\n",
        "except Exception:\n",
        "    KEY = ''\n",
        "if not KEY:\n",
        "    KEY = EMBEDDED_KEY\n",
        "if not KEY:\n",
        "    raise RuntimeError('未找到 P2M_API_KEY')\n",
        "os.environ['P2M_API_KEY'] = KEY\n",
        "print('P2M_API_KEY loaded, len =', len(KEY))\n",
    ]
    # cell3: CONFIG 固定 shard/NSHARD
    c3 = ''.join(cells[3]['source'])
    c3 = c3.replace("os.environ.get('KAGGLE_SHARD', '0')", "'%d'" % shard)
    c3 = c3.replace("os.environ.get('KAGGLE_NSHARD', '1')", "'%d'" % NSHARD)
    cells[3]['source'] = c3.splitlines(keepends=True)
    # cell4: PLAN + guard 改名
    c4 = ''.join(cells[4]['source'])
    c4 = c4.replace("PLAN = 'chunk_plan_grp05.json'", "PLAN = '%s'" % PLAN)
    c4 = c4.replace("P2M_GUARD_LINKS='grp05_open_links.json'", "P2M_GUARD_LINKS=''")
    c4 = c4.replace("P2M_BLOCK_INDEX='block_index_grp05.json'", "P2M_BLOCK_INDEX='block_index.json'")
    cells[4]['source'] = c4.splitlines(keepends=True)
    return nb


for i in range(NSHARD):
    d = os.path.join(OUT, 'grp22_shard%dof5' % i)
    os.makedirs(d, exist_ok=True)
    nb = build(i)
    json.dump(nb, open(os.path.join(d, 'worker.ipynb'), 'w'), ensure_ascii=False, indent=1)
    meta = {
        "id": "wubarry/grp22-cert-worker-s%do5" % i,
        "title": "grp22 part4 s70s76 cert worker s%do5" % i,
        "code_file": "worker.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": True,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    json.dump(meta, open(os.path.join(d, 'kernel-metadata.json'), 'w'), ensure_ascii=False, indent=1)
    print('built', d)
print('P2M key injected len =', len(P2M_KEY), '(not printed)')
