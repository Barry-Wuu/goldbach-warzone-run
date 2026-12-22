#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 plan 驱动的 Kaggle 分片 worker notebook（通用版）。

为什么必须自己打包内联，而不是沿用 grp05/grp22 那套「从 raw.githubusercontent 拉」：
    本仓库 2026-12-22 起是 **private**（为了不让 P2M key 躺在公开 git 历史里），
    raw.githubusercontent 对匿名请求 404 -> Kaggle worker 拉不到任何脚本，会直接
    ERROR（本机实测：5 个会话全是 KernelWorkerStatus.ERROR）。
    所以改成：CI（有仓库 checkout 权限）把脚本 + plan 打成 tar.gz，base64 塞进
    notebook 的第 1 个 cell，worker 在本地解包。

P2M key：只从环境变量 P2M_API_KEY 取（CI: secrets.P2M_API_KEY）。
    **绝不写进仓库** —— 仓库历史上就是因为这个泄漏过一把 key。

用法:
    P2M_API_KEY=xxx python gen_kaggle_fleet.py --plan chunk_plan_grp25_p5.json \\
        --grp grp25 --part part_5 --nshard 5 --out 'kaggle_fleet/p5_shard{i}of5'
"""
import argparse, base64, io, json, os, tarfile

WD = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(WD, 'kaggle_worker_grp05.ipynb')

NEEDED = [
    'p2m_ci_api.py', 'p2m_chunk_pipeline_fast.py', 'p2m_block_cover_fast.py',
    'p2m_pack_tight23.py', 'p2m_gen.py', 'p2m_gen_fast.py', 'p2m_fastfactor.py',
    'p2m_block_search.py', 'verify_sol.py',
    'emit_cover20_tight_idx.py', 'emit_cover20_tight_ext6.py',
    'emit_cover20_tight_ext7.py', 'p2m_tpl_ext6.lean', 'p2m_tpl_ext7.lean',
]


def build_bundle(plan_name):
    """脚本 + plan 打成 tar.gz 再 base64。"""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as tf:
        for name in NEEDED + [plan_name]:
            p = os.path.join(WD, name)
            if not os.path.exists(p):
                print('  skip (missing):', name)
                continue
            tf.add(p, arcname=name)
    return base64.b64encode(buf.getvalue()).decode('ascii')


def build_worker(shard, nshard, plan_name, grp, part, b64, nworkers, key):
    tpl = json.load(open(TPL, encoding='utf-8'))
    nb = json.loads(json.dumps(tpl))
    cells = nb['cells']

    cells[0]['source'] = [
        '# Kaggle 云端证书工人 · %s %s（Richstein 分段筛 Goldbach）\n' % (grp, part),
        '\n',
        '> %d 会话 x %d 核 = %d 核云端算力，分片算 %s %s 的 chunk 证书。\n'
        % (nshard, nworkers, nshard * nworkers, grp, part),
        '> 脚本包**内联**在 cell1（仓库是 private，拉不到 raw.githubusercontent）。\n',
        '> P2M key 由 CI 注入。\n',
    ]

    cells[1]['source'] = [
        '# ===== 1. 解开内联脚本包 =====\n',
        'import os, sys, base64, tarfile, io\n',
        "WD = '/kaggle/working/wz'\n",
        'os.makedirs(WD, exist_ok=True)\n',
        'os.chdir(WD)\n',
        'sys.path.insert(0, WD)\n',
        "_raw = base64.b64decode('B64HERE')\n",
        "with tarfile.open(fileobj=io.BytesIO(_raw), mode='r:gz') as _tf:\n",
        '    _tf.extractall(WD)\n',
        "print('bundle unpacked:', len(os.listdir(WD)), 'files')\n",
    ]
    cells[1]['source'] = [s.replace('B64HERE', b64) for s in cells[1]['source']]

    c2 = ''.join(cells[2]['source'])
    c2 = c2.replace("    KEY = os.environ.get('P2M_API_KEY', '')",
                    "    KEY = os.environ.get('P2M_API_KEY', '')\n"
                    "EMBEDDED_KEY = %r\n" % key)
    c2 = c2.replace("if not KEY:\n    raise RuntimeError",
                    "if not KEY:\n    KEY = EMBEDDED_KEY\nif not KEY:\n    raise RuntimeError")
    cells[2]['source'] = c2.splitlines(keepends=True)

    c3 = ''.join(cells[3]['source'])
    c3 = c3.replace("os.environ.get('KAGGLE_SHARD', '0')", repr(str(shard)))
    c3 = c3.replace("os.environ.get('KAGGLE_NSHARD', '1')", repr(str(nshard)))
    c3 = c3.replace("os.environ.get('KAGGLE_N', '4')", repr(str(nworkers)))
    cells[3]['source'] = c3.splitlines(keepends=True)

    c4 = ''.join(cells[4]['source'])
    c4 = c4.replace("PLAN = 'chunk_plan_grp05.json'", "PLAN = '%s'" % plan_name)
    c4 = c4.replace("P2M_GUARD_LINKS='grp05_open_links.json'", "P2M_GUARD_LINKS=''")
    c4 = c4.replace("P2M_BLOCK_INDEX='block_index_grp05.json'", "P2M_BLOCK_INDEX='block_index.json'")
    # plan 里的 '__links__' 是元信息（没有 b0），必须从分片键里剔除
    c4 = c4.replace("_all_keys = sorted(_pi, key=lambda k: _pi[k]['b0'])",
                    "_all_keys = sorted((k for k in _pi if not k.startswith('__')), "
                    "key=lambda k: _pi[k]['b0'])")
    cells[4]['source'] = c4.splitlines(keepends=True)
    return nb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', required=True)
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--nshard', type=int, default=5)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--out', required=True)
    ap.add_argument('--slug', default='grp25-part5-cert-worker-s%do5')
    ap.add_argument('--title', default='grp25 part5 cert worker s%do5')
    a = ap.parse_args()

    key = (os.environ.get('P2M_API_KEY') or '').strip()
    if not key:
        raise SystemExit('P2M_API_KEY 未设置：不要把 key 硬编码进仓库')

    print('打包脚本 + plan ...')
    b64 = build_bundle(a.plan)
    print('bundle base64 = %.1f KB' % (len(b64) / 1024.0))

    for i in range(a.nshard):
        d = os.path.join(WD, a.out.format(i=i))
        os.makedirs(d, exist_ok=True)
        nb = build_worker(i, a.nshard, a.plan, a.grp, a.part, b64, a.workers, key)
        json.dump(nb, open(os.path.join(d, 'worker.ipynb'), 'w'), ensure_ascii=False, indent=1)
        meta = {
            'id': 'wubarry/' + (a.slug % i),
            'title': (a.title % i),
            'code_file': 'worker.ipynb',
            'language': 'python',
            'kernel_type': 'notebook',
            'is_private': True,
            'enable_gpu': False,
            'enable_tpu': False,
            'enable_internet': True,
            'dataset_sources': [],
            'competition_sources': [],
            'kernel_sources': [],
        }
        json.dump(meta, open(os.path.join(d, 'kernel-metadata.json'), 'w'), ensure_ascii=False, indent=1)
        print('built', d)
    print('key injected len = %d (not printed)' % len(key))


if __name__ == '__main__':
    main()
