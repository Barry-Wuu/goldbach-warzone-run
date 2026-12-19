#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp14 持续池 runner（轮次重叠版）。

核心：chunk job 池子永不停——worker 提交完（NOWAIT, WAIT_SEC=0，交完即走）
立刻从队列取下一个，不等整批、不等平台验证。状态扫描在独立线程周期性做，
把仍 Open 且未提交的 chunk 补进队列。节点中途被别人证完：扫描发现即跳过；
pipeline 自身 stage 0 / emit 前 / 重投前也查，避免白算。
"""
import json, os, subprocess, sys, time, threading, queue
from concurrent.futures import ThreadPoolExecutor

WD = '/tmp/goldbach-warzone-run'
sys.path.insert(0, WD)
os.chdir(WD)
from p2m_ci_api import g

PLAN = os.environ.get('P2M_LR_PLAN', 'chunk_plan_grp14.json')
N = int(os.environ.get('N', '2'))  # 02:0x 干净并发扫描：P=5-8 吞吐到顶(2093-2116 blk/h)，N=2→8块进程为最优点；N=4→16进程反掉6%
SCAN_WORKERS = int(os.environ.get('SCAN_WORKERS', '24'))
SCAN_INTERVAL = int(os.environ.get('SCAN_INTERVAL', '90'))

_q = queue.Queue()
_inflight = set()          # 已入队/正在算的 key（避免重复派）
_submitted = set()         # 已提交给平台的 key（验证异步，不重复交）
_done = set()              # 已 Proved
_lock = threading.Lock()
_stop = threading.Event()


def log(*a):
    print('[lr14 %s] %s' % (time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a)), flush=True)


def node_status(tid):
    try:
        return g('/theorems/' + tid).get('status')
    except Exception:
        return None


def scan_loop(plan, keys):
    """独立线程：周期性扫描，把 Open 且未提交的 chunk 补进队列（轮次重叠）。"""
    from concurrent.futures import ThreadPoolExecutor as TPE
    first = True
    while not _stop.is_set():
        t0 = time.time()
        with TPE(SCAN_WORKERS) as ex:
            stats = list(ex.map(lambda k: node_status(plan[k]['tid']), keys))
        newdone = set()
        added = 0
        for key, st in zip(keys, stats):
            if st == 'Proved':
                newdone.add(key)
                continue
            with _lock:
                if key not in _inflight and key not in _submitted:
                    _inflight.add(key)
                    _q.put(key)
                    added += 1
        with _lock:
            for k in newdone:
                _done.add(k)
                _submitted.discard(k)   # 万一之前提交过但被别人证了，清理
        log('scan: proved=%d submitted=%d inflight=%d queued=%d | +%d in %.0fs'
            % (len(newdone), len(_submitted), len(_inflight), _q.qsize(), added, time.time() - t0))
        first = False
        _stop.wait(SCAN_INTERVAL)


def run_chunk(key, plan):
    env = dict(os.environ)
    env['P2M_API_KEY'] = open('/tmp/wz/key.txt').read().strip()
    env['P2M_PLAN'] = PLAN
    env['P2M_NOWAIT'] = '1'
    env['P2M_WAIT_SEC'] = '0'   # 交完即走，平台异步验证
    t0 = time.time()
    r = subprocess.run([sys.executable, 'p2m_chunk_pipeline_fast.py', key],
                       cwd=WD, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    tail = out.strip().splitlines()[-1] if out.strip() else ''
    submitted = ('submitted ' in out) or ('NOWAIT' in out) or ('proved by another' in out)
    return key, r.returncode, submitted, tail, round(time.time() - t0)


def worker(plan):
    """池子成员：提交完立刻取下一个，永不停。"""
    while not _stop.is_set():
        try:
            key = _q.get(timeout=3)
        except queue.Empty:
            continue
        try:
            key2, rc, submitted, tail, secs = run_chunk(key, plan)
            with _lock:
                _inflight.discard(key2)
                if submitted and rc == 0:
                    _submitted.add(key2)
            log('%s rc=%d %ss | %s' % (key2, rc, secs, tail[:95]))
        except Exception as e:
            with _lock:
                _inflight.discard(key)
            log('%s EXC %s' % (key, repr(e)[:100]))
        finally:
            _q.task_done()


def main():
    plan = json.load(open(os.path.join(WD, PLAN)))
    keys = sorted(plan, key=lambda k: plan[k]['b0'])
    log('plan=%d workers=%d scan_workers=%d scan_interval=%ds (continuous pool)'
        % (len(plan), N, SCAN_WORKERS, SCAN_INTERVAL))
    threading.Thread(target=scan_loop, args=(plan, keys), daemon=True).start()
    # 池子常驻：worker 不会退出，直到全部 Proved 由主循环判定
    pool = ThreadPoolExecutor(N)
    futs = [pool.submit(worker, plan) for _ in range(N)]
    try:
        while True:
            time.sleep(30)
            with _lock:
                ndone, nsub = len(_done), len(_submitted)
            if ndone >= len(plan):
                log('ALL DONE: %d/%d' % (ndone, len(plan)))
                _stop.set()
                break
    except KeyboardInterrupt:
        _stop.set()
    finally:
        for f in futs:
            f.cancel()
        pool.shutdown(wait=False)


if __name__ == '__main__':
    main()
