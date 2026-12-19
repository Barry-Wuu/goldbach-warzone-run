#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kaggle_fleet_guard.py — 维持 Kaggle 5 会话 x 4 核 = 20 核稳定在线（全部投给 grp05）。

每 90s 检查 5 个 worker 状态；任何非 RUNNING/QUEUED（到点/失败/取消）立即
用对应目录重推补位。补位目录 CONFIG 为 %5 分片（覆盖 chunk_plan_grp05.json 全部
chunk，无分片洞）。2026-12-19 起 kaggle 算力全部由 grp14 转投 grp05；
战区实质完成（抽样 Proved>=98%）后停止补位，避免空转。

注意：云端会话不受本地沙箱休眠影响，会自己跑满 11.5h；守护脚本只负责
"掉线自动补位"，即使被休眠杀掉，当前 20 核仍在云端稳定运行。
"""
import subprocess, sys, time, os, re, json, random

# 关键：API 调用必须带 key，否则全部 ERR 被误判为"非 Open"
os.environ.setdefault('P2M_API_KEY', open('/tmp/wz/key.txt').read().strip())

SLUGS = ['wubarry/grp05-cert-worker-s%do5' % i for i in range(5)]
DIRS  = ['/tmp/kaggle_worker_%d' % i for i in range(5)]
CHECK_INTERVAL = 90
PUSH_SEC = 41400  # 11.5h
HEALTHY = ('RUNNING', 'QUEUED')

def log(*a):
    print('[guard %s] %s' % (time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a)), flush=True)

def status(slug):
    try:
        r = subprocess.run([sys.executable, '-m', 'kaggle', 'kernels', 'status', slug],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        m = re.search(r'KernelWorkerStatus\.(\w+)', r.stdout.decode('utf-8', 'replace'))
        return m.group(1) if m else 'UNKNOWN'
    except Exception as e:
        return 'ERR:' + repr(e)[:40]

def warzone_proved_frac():
    """抽样平台 120 个 chunk，返回 Proved 占比。ERR 计入分母 -> 拉低比例 -> 不会误判完成。"""
    try:
        sys.path.insert(0, '/tmp/goldbach-warzone-run')
        os.chdir('/tmp/goldbach-warzone-run')
        from p2m_ci_api import g
        from concurrent.futures import ThreadPoolExecutor
        p = json.load(open('chunk_plan_grp05.json'))
        ks = sorted(p, key=lambda k: p[k]['b0'])
        random.seed(7)
        s = random.sample(ks, min(120, len(ks)))
        def st(k):
            try: return g('/theorems/' + p[k]['tid']).get('status')
            except Exception: return 'ERR'
        with ThreadPoolExecutor(24) as ex:
            r = list(ex.map(st, s))
        from collections import Counter
        c = Counter(r)
        log('sample120: %s' % dict(c))
        return c.get('Proved', 0) / len(r)
    except Exception:
        return 0.0  # 查不到就当作未完成，继续守

def push(i):
    d = DIRS[i]
    if not os.path.exists(d + '/kernel-metadata.json'):
        log('push s%d SKIP: dir missing' % i)
        return False
    try:
        r = subprocess.run(
            [sys.executable, '-m', 'kaggle', 'kernels', 'push', '-p', d, '-t', str(PUSH_SEC)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=200)
        out = r.stdout.decode('utf-8', 'replace').strip()
        ok = 'successfully pushed' in out.lower() or r.returncode == 0
        log('push s%d rc=%d %s' % (i, r.returncode, out[-180:]))
        return ok
    except Exception as e:
        log('push s%d EXC %s' % (i, repr(e)[:90]))
        return False

def main():
    log('START: guard %d sessions (20 cores), interval=%ds' % (len(SLUGS), CHECK_INTERVAL))
    consecutive_full = 0
    while True:
        try:
            frac = warzone_proved_frac()
            if frac >= 0.98:
                consecutive_full += 1
                log('warzone Proved frac=%.3f (full=%d/2)' % (frac, consecutive_full))
                if consecutive_full >= 2:
                    log('ALL DONE: stop guarding (Proved>=98% twice)')
                    break
            else:
                consecutive_full = 0
                for i, slug in enumerate(SLUGS):
                    st = status(slug)
                    if st in HEALTHY:
                        log('s%d %s OK' % (i, st))
                    else:
                        log('s%d %s -> DEAD, respawn (with %%5 shard)' % (i, st))
                        push(i)
                        time.sleep(6)  # 给 Kaggle 释放会话槽位
        except Exception as e:
            log('loop EXC %s' % repr(e)[:110])
        time.sleep(CHECK_INTERVAL)

if __name__ == '__main__':
    main()
