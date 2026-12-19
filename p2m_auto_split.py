#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动拆块守护：CI 里 chunk job 因覆盖洞失败时，自动建两个 10 块半节点并登记。

为什么需要
----------
chunk job 的 ext2 -> ext3 回退只能救回「fr <= 1.77e9」的洞；再宽的洞
（需要 POOL >= 45k）ext3 也救不了，而 ext4 宽池模板的 PR 字面量比 ext2 大 12.7 KB，
20 块一个文件塞不进 1 MB 上限。唯一出路是把该 chunk 拆成两个 10 块半节点
（10 块 + ext4 ≈ 555 KB），由 CI 用宽池证掉。

流程
----
  1) 扫最近若干个 CI run 的失败 chunk job 日志，找 'no restorable q for hole'
  2) 该 chunk 还没被拆、且节点仍是 Open -> 建两个半节点（submit-problem）
  3) 轮询到半节点 tid，写进 split_chunks_grp04.json + chunk_plan_grp04.json
  4) 把这两个文件推上仓库（CI 下一轮就会派工证它们）
  5) link 归约由 p2m_sweep.py 的 expand_split() 自动从 25 分支变 26 分支

用法: python auto_split.py [--loop 180]   # 默认常驻，每 3 分钟扫一轮
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, urllib.error, base64

WD = '/workspace/warzone'
TOK = open('/workspace/.work/act.py').read().split("TOK='")[1].split("'")[0]
GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'
H = {'User-Agent': 'x', 'Authorization': 'Bearer ' + TOK}
PY_API_KEY = json.load(open('/workspace/prove2me_workspace/credentials.json'))['api_key']
os.environ['P2M_API_KEY'] = PY_API_KEY
sys.path.insert(0, WD)
from p2m_ci_api import g, post
import importlib.util

ZONE = os.environ.get('P2M_ZONE', 'grp04')
PREP = os.environ.get('P2M_PREP', 'p2m_grp04_prep')
PLAN_NAME = os.environ.get('P2M_PLAN_NAME', 'chunk_plan_grp04.json')
REG = os.path.join(WD, 'split_chunks_%s.json' % ZONE)
PLAN = os.path.join(WD, PLAN_NAME)

def half_prob(k, h):
    nm = '%s%sb_h%d' % (PREFIX, k, h)
    b0 = BASE + (k - 1) * CHUNK + (h - 1) * 10
    link = 's%02d' % ((k - 1) // PREPM.NCHUNK + 1)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d half %d of 2)'
                         % (b0, b0 + 9, ZONE, k, h),
        'formal_statement': PREPM.theorem_body(PREPM.short(nm), b0, b0 + 10),
        'natural_language_statement': PREPM.natural_language(
            b0, b0 + 10,
            'one of the two contiguous 10-block halves of chunk %d of link %s' % (k, link),
            PREPM.PREFIX + link),
        'preamble': PREPM.PREAMBLE,
        'source': PREPM.SOURCE,
        'tags': PREPM.TAGS,
    }


def log(*a):
    print('[autosplit %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def load_prep(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location('prep_' + name, os.path.join(WD, name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def find_tid(name):
    suffix = '_'.join(name.split('_')[-2:])
    for off in (0, 100):
        try:
            r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (suffix, off))
        except Exception:
            return None
        for t in (r.get('theorems') or []):
            if t.get('theorem_name') == name:
                return t.get('theorem_id')
        if len(r.get('theorems') or []) < 100:
            break
    return None


def gh(path, method='GET', data=None):
    body = json.dumps(data).encode() if data is not None else None
    try:
        r = urllib.request.urlopen(urllib.request.Request(GH + path, data=body, method=method,
                                                          headers=H), timeout=180)
        t = r.read().decode()
        return json.loads(t) if t.strip() else {}
    except urllib.error.HTTPError as e:
        return {'__err': e.code, 'body': e.read().decode()[:200]}


def push(path, msg):
    d = gh('/repos/%s/contents/%s?ref=main' % (REPO, path))
    content = open(os.path.join(WD, path), 'rb').read()
    p = {'message': msg, 'content': base64.b64encode(content).decode(), 'branch': 'main'}
    if d.get('sha'):
        p['sha'] = d['sha']
    r = gh('/repos/%s/contents/%s' % (REPO, path), 'PUT', p)
    ok = r.get('content', {}).get('sha')
    log('push', path, '->', 'OK' if ok else str(r)[:160])
    return bool(ok)


PREPM = load_prep(PREP)
PREFIX = PREPM.PREFIX
BASE = PREPM.BASE
CHUNK = PREPM.CHUNK


def failed_hole_chunks(max_runs=10):
    """返回 {chunk_key: (run_id, block)} —— ext2/ext3 都救不回来的洞。"""
    runs = gh('/repos/%s/actions/runs?per_page=%d' % (REPO, max_runs)).get('workflow_runs', [])
    out = {}
    for run in runs:
        jobs = gh('/repos/%s/actions/runs/%d/jobs?per_page=100' % (REPO, run['id'])).get('jobs', [])
        for j in jobs:
            if j.get('conclusion') != 'failure' or not j['name'].startswith('chunk'):
                continue
            m0 = re.search(r'%s_k(\d+[a-z]?)' % ZONE, j['name'])
            if not m0:
                continue
            key = '%s_k' % ZONE + m0.group(1)
            if key in out:
                continue
            logtxt = subprocess.run(
                ['curl', '-sL', '-H', 'Authorization: Bearer ' + TOK,
                 GH + '/repos/%s/actions/jobs/%d/logs' % (REPO, j['id'])],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180).stdout.decode('utf-8', 'replace')
            m = re.search(r'no restorable q for hole \d+ \(block (\d+)\)', logtxt)
            if m:
                out[key] = (run['id'], int(m.group(1)))
    return out


def ensure_split(key):
    """给一个出洞的 chunk 建两个半节点；返回是否成功登记。"""
    k = key.split('_k')[1].rstrip('b')
    kn = int(k)
    try:
        reg = json.load(open(REG, encoding='utf-8'))
    except Exception:
        reg = {}
    if str(kn) in reg:
        return False
    plan = json.load(open(PLAN, encoding='utf-8'))
    tid = plan.get(key, {}).get('tid')
    if not tid:
        log(key, 'plan 里没有 tid，跳过')
        return False
    st = g('/theorems/%s' % tid).get('status')
    if st == 'Proved':
        log(key, '已经被证过（%s），不需要拆' % st)
        return False
    log(key, '出洞且未证 -> 建两个 10 块半节点')
    for h in (1, 2):
        nm = '%sk%04db_h%d' % (PREFIX, kn, h)
        r = post('/submit-problem', {'problems': [half_prob(kn, h)]})
        jobs = r.get('jobs') or []
        errs = r.get('errors') or []
        log('  ', nm, '->', '%d jobs' % len(jobs) if jobs else ('错误: %s' % str(errs)[:140]))
        time.sleep(3)
    # 等发布，收集 tid
    tids = []
    for h in (1, 2):
        nm = '%sk%04db_h%d' % (PREFIX, kn, h)
        tid2 = None
        for _ in range(20):
            tid2 = find_tid(nm)
            if tid2:
                break
            time.sleep(15)
        tids.append(tid2)
        log('  ', nm, '->', tid2)
        if not tid2:
            return False
    b0 = BASE + (kn - 1) * CHUNK
    reg[str(kn)] = {'b0': b0,
                    'halves': [{'name': '%sk%04db_h1' % (PREFIX, kn), 'tid': tids[0],
                                'b0': b0, 'nb': 10},
                               {'name': '%sk%04db_h2' % (PREFIX, kn), 'tid': tids[1],
                                'b0': b0 + 10, 'nb': 10}]}
    json.dump(reg, open(REG, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    for i, h in enumerate(reg[str(kn)]['halves']):
        plan['%s_k%04db_h%d' % (ZONE, kn, i + 1)] = {
            'tid': h['tid'], 'b0': h['b0'], 'nb': 10,
            'fok': '5988285455', 'emit': 'emit_cover20_tight_ext4.py',
            'link': 's%02d' % ((kn - 1) // 25 + 1), 'name': h['name']}
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    push('split_chunks_%s.json' % ZONE, 'chore(%s): 自动拆块 %s（CI 覆盖洞）' % (ZONE, key))
    push(PLAN_NAME, 'chore(%s): plan 纳入 %s 的半块任务' % (ZONE, key))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loop', type=int, default=0, help='常驻轮询间隔秒（0 = 只跑一轮）')
    ap.add_argument('--runs', type=int, default=10)
    a = ap.parse_args()
    while True:
        try:
            holes = failed_hole_chunks(a.runs)
            log('扫描到出洞 chunk: %s' % (sorted(holes) or '无'))
            for key in sorted(holes):
                ensure_split(key)
        except Exception as e:
            log('轮询出错: %r' % (e,))
        if not a.loop:
            return 0
        time.sleep(a.loop)


if __name__ == '__main__':
    sys.exit(main())
