#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GitHub Actions 专用证书驱动：自身算力跑 pipeline，提交证书到 Prove2Me。

与 run_fleet_local.py local 的区别：
  - 不检查 /tmp/wz/key.txt（GH runner 上没有），key 从 env P2M_API_KEY 读
    （p2m_ci_api.token() 直接读 os.environ['P2M_API_KEY']，子进程继承即可）。
  - 提交前先查平台状态，跳过已 Proved 的 chunk（两条线/多次跑不重复）。
  - NOWAIT 模式：提交即走，验证交平台异步。
  - 20 路并发（GH public runner 4vCPU，IO 密集为主）。

用法:
  P2M_API_KEY=... P2M_PLAN=chunk_plan_grp02_p5_verify.json \
    python3 gh_fleet_driver.py --plan chunk_plan_grp02_p5_verify.json --workers 20
"""
import argparse, json, os, sys, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

PY = sys.executable
PIPE = os.path.join(WD, 'p2m_chunk_pipeline_fast.py')


def log(*a):
    print('[gh-fleet %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def chunk_status(tid):
    r = g('/theorems/' + tid)
    return r.get('status', 'ERR') if '__err' not in r else 'ERR'


def main():
    ap = argparse.ArgumentParser(description='GH Actions 证书驱动（自身算力，20 路并发）')
    ap.add_argument('--plan', required=True, help='chunk plan 文件')
    ap.add_argument('--workers', type=int, default=20, help='并发路数（默认 20）')
    ap.add_argument('--shard', type=int, default=0, help='matrix 分片编号（0-based）')
    ap.add_argument('--nshard', type=int, default=1, help='matrix 分片总数（1=不分片）')
    ap.add_argument('--timeout', type=int, default=900, help='单 chunk 超时秒')
    ap.add_argument('--skip-proved', action='store_true', default=True,
                    help='提交前跳过已 Proved 的 chunk（默认开）')
    ap.add_argument('--no-skip-proved', dest='skip_proved', action='store_false')
    args = ap.parse_args()

    if not os.environ.get('P2M_API_KEY'):
        log('缺少 P2M_API_KEY 环境变量'); sys.exit(1)
    if not os.path.exists(args.plan):
        log('plan 不存在:', args.plan); sys.exit(1)

    d = json.load(open(args.plan, encoding='utf-8'))
    keys = sorted(k for k in d if not k.startswith('__'))
    # matrix 分片：每个 job 只处理 keys[shard::nshard]，避免 20 路挤在 4vCPU 上超卖
    if args.nshard > 1:
        keys = keys[args.shard::args.nshard]
    log('plan:', args.plan, '本片 chunk:', len(keys),
        '(shard %d/%d)' % (args.shard, args.nshard) if args.nshard > 1 else '')

    # 查平台状态，跳过已 Proved（两条线/多次跑不重复）
    todo = keys
    if args.skip_proved:
        with ThreadPoolExecutor(12) as ex:
            sts = dict(zip(keys, ex.map(lambda k: chunk_status(d[k]['tid']), keys)))
        cnt = Counter(sts.values())
        log('平台状态:', dict(cnt))
        todo = [k for k in keys if sts[k] != 'Proved']
        log('跳过已 Proved:', len(keys) - len(todo), '待证:', len(todo))

    if not todo:
        log('没有待证 chunk，退出'); return

    env = os.environ.copy()
    env['P2M_PLAN'] = args.plan
    env['P2M_NOWAIT'] = '1'
    env['P2M_WAIT_SEC'] = '0'

    def run_one(k):
        cmd = [PY, PIPE, k, '1']
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=args.timeout, env=env, cwd=WD)
            tail = (r.stdout or '').strip().split('\n')[-1]
            return k, r.returncode, tail[:100]
        except subprocess.TimeoutExpired:
            return k, -1, 'TIMEOUT'

    log('并发', args.workers, '路开始提交证书...')
    results = []
    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        for k, rc, tail in ex.map(run_one, todo):
            results.append((k, rc, tail))
            log('  %-18s rc=%d %s' % (k, rc, tail))

    rc_cnt = Counter('OK' if rc == 0 else ('TIMEOUT' if rc == -1 else 'FAIL')
                     for _, rc, _ in results)
    log('完成: %d 个, 耗时 %ds, 结果 %s' % (len(results), round(time.time() - t0), dict(rc_cnt)))

    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if summ:
        with open(summ, 'a', encoding='utf-8') as f:
            f.write('### GH 线证书提交\n\n')
            f.write('- plan: `%s`\n' % args.plan)
            f.write('- 待证: %d / 总 %d\n' % (len(todo), len(keys)))
            f.write('- 结果: %s\n' % dict(rc_cnt))


if __name__ == '__main__':
    main()
