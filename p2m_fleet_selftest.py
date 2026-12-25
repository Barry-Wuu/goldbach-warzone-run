#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""造一个短命的 fleet 内核（selftest）：每格写探针，跑完把日志 dump 出来。

用途（2026-12-25）：Kaggle 内核在 RUNNING 时拿不到输出（kaggle kernels output 只能取
已结束的 run），线上 7 个内核一旦卡住就是黑盒。这个 selftest 用同一个 worker 模板造一个
budget 很短的内核，每一格都往 /kaggle/working/probe.log 写探针，跑完就能看清卡在第几格。

用法（CI 里跑，密钥走 secret）：
    python3 p2m_fleet_selftest.py --grp grp04 --tag p11 --budget 600 --owner barrywuqq1
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_p8_kaggle_fleet as G  # noqa: E402

PROBE_HELPER = [
    'def _probe(msg):',
    '    try:',
    "        with open('/kaggle/working/probe.log', 'a') as _pf:",
    "            _pf.write(msg + chr(10))",
    '    except Exception:',
    '        pass',
    '',
]

NEW_LOOP = [
    'import time as _t',
    "_probe('cell1 start, files=%d' % len(FILES))",
    'for n in FILES:',
    '    _t0 = _t.time()',
    '    try:',
    '        _r = fetch(n, deadline=90)',
    '    except Exception as _e:',
    "        _probe('cell1 FAILED %s after %ds %r' % (n, _t.time()-_t0, _e))",
    '        continue',
    "    print('%-34s %d bytes' % _r)",
    "    _probe('cell1 fetched %s bytes=%s in %ds' % (n, _r[1], _t.time()-_t0))",
]


def patch_cell1(c1):
    c1 = ''.join(c1) if isinstance(c1, list) else c1
    out = []
    for ln in c1.splitlines(keepends=True):
        s = ln.strip()
        if s.startswith('for n in FILES:'):
            out.extend(x + chr(10) for x in PROBE_HELPER)
            out.extend(x + chr(10) for x in NEW_LOOP)
            continue
        if s.startswith('dl = 45 * 60'):
            continue
        if s.startswith("print('%-34s %d bytes' % fetch(n, deadline=dl))"):
            continue
        out.append(ln)
    return ''.join(out)


def patch_cell4(c4):
    txt = ''.join(c4) if isinstance(c4, list) else c4
    lines = txt.splitlines(keepends=True)
    new_log = [
        'def log(*a):',
        "    _msg = '[kaggle s%d %s] %s' % (KAGGLE_SHARD, time.strftime('%H:%M:%S'), ' '.join(str(x) for x in a))",
        '    print(_msg, flush=True)',
        '    try:',
        "        with open(os.path.join(WD, 'worker_selftest.log'), 'a') as _f:",
        '            _f.write(_msg + chr(10))',
        '    except Exception:',
        '        pass',
    ]
    out = []
    hit = False
    found = False
    for ln in lines:
        if not hit and ln.startswith('def log(*a):'):
            out.extend(x + chr(10) for x in new_log)
            hit = True
            found = True
            continue
        if hit:
            if ln.startswith('def ') or ln.startswith('def node_status'):
                hit = False
            else:
                continue
        out.append(ln)
    if not found:
        print('WARN: 没找到 log()，日志文件可能缺', file=sys.stderr)
    return ''.join(out)


def resolve_parent(grp, tag):
    # 生成器默认回落到 part8_grp_parents.json，而 p8 的 grp04 早就 Proved 了 ——
    # worker 一进 scan_loop 就会判定「父已证」而自杀，selftest 必须传对的父 tid。
    cands = []
    if tag[1:].isdigit():
        cands.append('part%s_grp_parents.json' % tag[1:])
    cands += ['part11_grp_parents.json', 'part8_grp_parents.json']
    for p in cands:
        try:
            tid = json.load(open(p, encoding='utf-8')).get(grp, {}).get('tid', '')
            if tid:
                print('parent_tid from', p, '=', tid)
                return tid
        except Exception:
            continue
    return ''


def build_selftest(grp, tag, budget, out_dir, slug, owner, parent_tid=''):
    if not parent_tid:
        parent_tid = resolve_parent(grp, tag)
    G.build(grp, 0, 7, out_dir, slug, slug, 0, owner=owner, cap=1, tag=tag, parent_tid=parent_tid)
    nb_path = os.path.join(out_dir, 'worker.ipynb')
    nb = json.load(open(nb_path))
    cells = nb['cells']
    c3 = ''.join(cells[3]['source'])
    c3 = c3.replace('TIME_BUDGET   = 11 * 3600 + 30 * 60', 'TIME_BUDGET   = %d' % budget)
    c3 = c3.replace("SCAN_INTERVAL = int('240')", "SCAN_INTERVAL = int('120')")
    c3 = c3.replace("KAGGLE_N      = int('4')", "KAGGLE_N      = int('2')")
    cells[3]['source'] = c3.splitlines(keepends=True)
    cells[4]['source'] = patch_cell4(cells[4]['source']).splitlines(keepends=True)
    cells[1]['source'] = patch_cell1(cells[1]['source']).splitlines(keepends=True)
    for idx, tagname in ((2, 'cell2 key ok'), (3, 'cell3 config ok')):
        _pl = 'try:' + chr(10) + "    open('/kaggle/working/probe.log', 'a').write(" + repr(tagname) + ' + chr(10))' + chr(10) + 'except Exception:' + chr(10) + '    pass' + chr(10)
        src = ''.join(cells[idx]['source']) + chr(10) + _pl
        cells[idx]['source'] = src.splitlines(keepends=True)
    tail = [
        '# ===== selftest 收尾：把探针和 worker 日志整份打出来 =====',
        'import os as _os',
        "for _f in ('/kaggle/working/probe.log', _os.path.join(WD, 'worker_selftest.log')):",
        "    print('=== ' + _f, _os.path.exists(_f))",
        '    if _os.path.exists(_f):',
        "        print(open(_f, encoding='utf-8', errors='replace').read()[-20000:])",
        "print('SELFTEST DONE')",
    ]
    cells.append({'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [],
                  'source': [l + chr(10) for l in tail]})
    json.dump(nb, open(nb_path, 'w'), ensure_ascii=False, indent=1)
    return nb_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', default='grp04')
    ap.add_argument('--tag', default='p11')
    ap.add_argument('--budget', type=int, default=600)
    ap.add_argument('--owner', default='barrywuqq1')
    ap.add_argument('--slug', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--parent-tid', default='')
    ap.add_argument('--wait', type=int, default=0)
    args = ap.parse_args()
    owner = args.owner
    slug = args.slug or ('%s/%s-%s-cert-worker-selftest' % (owner, args.tag, args.grp))
    out_dir = args.out or ('/tmp/selftest_%s_%s' % (args.tag, args.grp))
    os.makedirs(out_dir, exist_ok=True)
    # G.build 期望的 slug_prefix 不带 owner（它自己拼 '%s/%s-s%do%d'）
    prefix = slug.split('/')[-1]
    real_slug = '%s/%s-s0o1' % (owner, prefix)
    nb = build_selftest(args.grp, args.tag, args.budget, out_dir, prefix, owner,
                        parent_tid=args.parent_tid)
    slug = real_slug
    print('built', nb, '->', slug)
    env = dict(os.environ)
    tok_env = {'wubarry': 'KAGGLE_TOKEN', 'barrywuqq0': 'KAGGLE_TOKEN_0',
               'barrywuqq1': 'KAGGLE_TOKEN_1'}[owner]
    env['KAGGLE_API_TOKEN'] = os.environ[tok_env]
    r = subprocess.run([sys.executable, '-m', 'kaggle', 'kernels', 'push', '-p', out_dir],
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    print(r.stdout.decode('utf-8', 'replace')[-1500:])
    if r.returncode != 0:
        raise SystemExit('push failed rc=%d' % r.returncode)
    t0 = time.time()
    while time.time() - t0 < (args.wait or (args.budget + 900)):
        s = subprocess.run([sys.executable, '-m', 'kaggle', 'kernels', 'status', slug],
                           env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        txt = s.stdout.decode('utf-8', 'replace').strip()
        print('[%s] %s' % (time.strftime('%H:%M:%S'), txt[-120:]), flush=True)
        if 'RUNNING' not in txt and 'QUEUED' not in txt and 'PENDING' not in txt:
            break
        time.sleep(30)
    dl = os.path.join(os.getcwd(), 'kaggle_out_selftest')
    os.makedirs(dl, exist_ok=True)
    o = subprocess.run([sys.executable, '-m', 'kaggle', 'kernels', 'output', slug, '-p', dl],
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    out = o.stdout.decode('utf-8', 'replace')
    print('===== SELFTEST CLI OUTPUT =====')
    print(out[-3000:])
    # kaggle kernels output 会把内核的运行日志也落成 .log 文件；这就是我们真正要的东西
    for root, _dirs, files in os.walk(dl):
        for f in sorted(files):
            p = os.path.join(root, f)
            try:
                body = open(p, encoding='utf-8', errors='replace').read()
            except Exception as e:
                body = 'READ FAIL %r' % e
            print('===== FILE %s (%d bytes) =====' % (f, len(body)))
            print(body[-14000:])


if __name__ == '__main__':
    main()