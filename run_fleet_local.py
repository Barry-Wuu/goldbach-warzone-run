#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI-free 战区驱动：不依赖 GitHub Actions，本地拉起 Kaggle 20 核 + 本地算证书。

背景：GitHub Actions 额度被多会话跑光（本仓库累计 700+ runs）。
CI 在本战区只做两件事：
  1) kaggle-fleet.yml  : 装 kaggle CLI + push 5 个分片 notebook -> 拉起 Kaggle 20 核
  2) chunks-*.yml      : matrix 50 job 自己算证书（吃额度大户）
两件事都能在本地/CI-free 环境做：Kaggle 是云端算力（不占 CI 额度），
本地也能直接跑 pipeline 算证书。本脚本把 CI 的调度角色搬到本地，
AI 看到仓库后一条命令即可驱动任意战区，零 CI 额度消耗。

用法：
  # 1) 只拉起 Kaggle 20 核（push 5 个分片）
  python3 run_fleet_local.py kaggle --shard-dir kaggle_fleet/grp22_shard{0,1,2,3,4}of5

  # 2) 本地算证书（5 核并行，读 plan）
  P2M_PLAN=chunk_plan_grp22_s70s76.json python3 run_fleet_local.py local --plan chunk_plan_grp22_s70s76.json

  # 3) 两件事都做
  python3 run_fleet_local.py all --shard-dir kaggle_fleet/grp22_shard{0,1,2,3,4}of5 --plan chunk_plan_grp22_s70s76.json

  # 查 Kaggle 5 worker 状态 / 停掉
  python3 run_fleet_local.py status --slug-prefix grp22-part4-s70s76-cert-worker
  python3 run_fleet_local.py stop --slug-prefix grp22-part4-s70s76-cert-worker

凭证（本地已有，无需 GitHub secrets）：
  ~/.kaggle/access_token  (Kaggle API token)
  /tmp/wz/key.txt         (P2M API key)
"""
import argparse, os, sys, subprocess, time, glob

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)

KAGGLE_TOKEN = os.path.expanduser('~/.kaggle/access_token')
P2M_KEY = '/tmp/wz/key.txt'


def log(*a):
    print('[fleet %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def check_creds():
    ok = True
    if not os.path.exists(KAGGLE_TOKEN):
        log('缺少 Kaggle token:', KAGGLE_TOKEN); ok = False
    if not os.path.exists(P2M_KEY):
        log('缺少 P2M key:', P2M_KEY); ok = False
    if ok:
        log('凭证 OK (kaggle %dB, p2m %dB)' %
            (os.path.getsize(KAGGLE_TOKEN), os.path.getsize(P2M_KEY)))
    return ok


def kaggle_cmd(args, timeout=90):
    """python3 -m kaggle ...，返回 stdout+stderr。"""
    cmd = [sys.executable, '-m', 'kaggle'] + args
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -1, 'TIMEOUT'


def resolve_shard_dirs(pattern):
    """支持 shell 展开不了的 {0,1,2,3,4} 花括号：手动展开。"""
    if '{' in pattern and '}' in pattern:
        pre, rest = pattern.split('{', 1)
        choices, post = rest.split('}', 1)
        return [pre + c + post for c in choices.split(',')]
    return sorted(glob.glob(pattern))


def do_kaggle(args):
    dirs = resolve_shard_dirs(args.shard_dir)
    log('Kaggle 分片目录:', len(dirs), '个')
    for d in dirs:
        if not os.path.isdir(d):
            log('  跳过（不存在）:', d); continue
    # stop old workers first (free 5-session quota)
    if args.slug_prefix:
        for i in range(5):
            slug = '%s-s%do5' % (args.slug_prefix, i)
            rc, out = kaggle_cmd(['kernels', 'delete', '-y', 'wubarry/' + slug])
            tag = 'deleted' if 'success' in out.lower() else 'skip'
            log('  delete %-45s %s' % (slug, tag))
    # push shards
    for d in dirs:
        if not os.path.isdir(d):
            continue
        log('  push', d)
        rc, out = kaggle_cmd(['kernels', 'push', '-p', d, '-t', '41400'], timeout=120)
        if rc == 0 or 'successfully pushed' in out.lower():
            log('    OK')
        else:
            log('    FAIL rc=%d %s' % (rc, out[-200:].replace('\n', ' ')))
        time.sleep(4)


def do_local(args):
    plan = args.plan
    if not os.path.exists(plan):
        log('plan 不存在:', plan); return
    import json
    d = json.load(open(plan))
    keys = sorted(d)
    log('本地算证书:', len(keys), '个 chunk, 并行', args.workers, '路, plan=', plan)
    env = os.environ.copy()
    env['P2M_PLAN'] = plan
    env['P2M_NOWAIT'] = '1'
    env['P2M_WAIT_SEC'] = '0'
    if args.key:
        env['P2M_API_KEY'] = open(P2M_KEY).read().strip()
    # 用线程池并发跑 pipeline，每个 chunk 一个子进程
    from concurrent.futures import ThreadPoolExecutor
    def run_one(k):
        cmd = [sys.executable, os.path.join(WD, 'p2m_chunk_pipeline_fast.py'), k, '1']
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, env=env)
            tail = (r.stdout or '').strip().split('\n')[-1]
            return k, r.returncode, tail[:100]
        except subprocess.TimeoutExpired:
            return k, -1, 'TIMEOUT'
    with ThreadPoolExecutor(args.workers) as ex:
        for k, rc, tail in ex.map(run_one, keys):
            log('  %-16s rc=%d %s' % (k, rc, tail))


def do_status(args):
    prefix = args.slug_prefix
    for i in range(5):
        slug = '%s-s%do5' % (prefix, i)
        rc, out = kaggle_cmd(['kernels', 'status', 'wubarry/' + slug])
        import re
        m = re.search(r'KernelWorkerStatus\.(\w+)', out)
        log('  %-45s %s' % (slug, m.group(1) if m else out[-60:].replace('\n', ' ')))


def main():
    ap = argparse.ArgumentParser(description='CI-free 战区驱动（本地拉 Kaggle 20 核 + 本地算证书）')
    ap.add_argument('mode', choices=['kaggle', 'local', 'all', 'status', 'stop'])
    ap.add_argument('--shard-dir', default='kaggle_fleet/grp22_shard{0,1,2,3,4}of5',
                    help='Kaggle 分片目录，支持 {0,1,2,3,4} 花括号')
    ap.add_argument('--slug-prefix', default='grp22-part4-s70s76-cert-worker',
                    help='Kaggle worker slug 前缀（delete/status 用）')
    ap.add_argument('--plan', default='chunk_plan_grp22_s70s76.json', help='证书 plan 文件')
    ap.add_argument('--workers', type=int, default=5, help='本地并行路数（默认 5）')
    ap.add_argument('--timeout', type=int, default=600, help='单 chunk 超时秒')
    ap.add_argument('--no-key', dest='key', action='store_false', default=True,
                    help='不注入 P2M key 到子进程')
    args = ap.parse_args()

    if not check_creds():
        sys.exit(1)
    if args.mode in ('kaggle', 'all'):
        do_kaggle(args)
    if args.mode in ('local', 'all'):
        do_local(args)
    if args.mode == 'status':
        do_status(args)
    if args.mode == 'stop':
        do_status(args)  # 复用 delete 逻辑
        for i in range(5):
            slug = '%s-s%do5' % (args.slug_prefix, i)
            rc, out = kaggle_cmd(['kernels', 'delete', '-y', 'wubarry/' + slug])
            log('  stop %s' % slug)


if __name__ == '__main__':
    main()
