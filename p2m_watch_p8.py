#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""part_8 进度看门狗（完全自给自足版：单文件，无本地依赖）。

用途：任何一个新沙箱 / 定时任务，只要能上网就能跑：
    curl -sL https://raw.githubusercontent.com/Barry-Wuu/goldbach-warzone-run/main/p2m_watch_p8.py -o p2m_watch_p8.py
    python3 -u p2m_watch_p8.py

环境变量（MCode secret 自动注入）：
  GITHUB_PAT  —— 读 GitHub repo 里的 state/plan（repo public，缺 token 也能读，限流 60/h）
  P2M_API_KEY —— 查 prove2.me 平台节点真实状态；缺失时回退读
                 /workspace/prove2me_workspace/credentials.json 或 ~/credentials.json，
                 仍然没有则只能看 GitHub 侧估算。

输出：active grp、已完成 grp、父节点状态、chunk 进度 /2000、速率、GH 舰队状态。
返回码：0 正常；2 链条停摆（无 active run 且 1 小时无进展）。
"""
import base64, json, os, sys, time, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

GH = 'https://api.github.com'
P2M_BASE = 'https://prove2.me/api/v1'
REPO = 'Barry-Wuu/goldbach-warzone-run'
PAT = os.environ.get('GITHUB_PAT', '').strip()
P2M = os.environ.get('P2M_API_KEY', '').strip()

if not P2M:
    for _p in ('/workspace/prove2me_workspace/credentials.json',
               os.path.expanduser('~/credentials.json'),
               os.path.expanduser('~/.prove2me/credentials.json')):
        try:
            P2M = json.load(open(_p))['api_key']
            break
        except Exception:
            pass

SNAP = os.path.join(os.path.expanduser('~'), 'p8watch_snap.json')
try:
    os.makedirs(os.path.dirname(SNAP), exist_ok=True)
except Exception:
    pass

if not P2M:
    print('!! 缺 P2M_API_KEY（secret 未注入，且找不到 credentials.json）——只能看 GitHub 侧')

_tok = {'v': None, 'exp': 0}
_tlock = threading.Lock()


def p2m_token():
    global _tok
    if _tok['v'] and time.time() <= _tok['exp'] - 60:
        return _tok['v']
    with _tlock:
        if _tok['v'] and time.time() <= _tok['exp'] - 60:
            return _tok['v']
        last = None
        for attempt in range(6):
            try:
                req = urllib.request.Request(
                    P2M_BASE + '/agent/refresh',
                    headers={'User-Agent': 'p8watch', 'Content-Type': 'application/json'},
                    data=json.dumps({'api_key': P2M}).encode(), method='POST')
                r = json.loads(urllib.request.urlopen(req, timeout=60).read())
                _tok['v'] = r['access_token']
                try:
                    pl = _tok['v'].split('.')[1]
                    pl += '=' * (-len(pl) % 4)
                    _tok['exp'] = json.loads(base64.urlsafe_b64decode(pl)).get('exp', time.time() + 3000)
                except Exception:
                    _tok['exp'] = time.time() + 3000
                return _tok['v']
            except Exception as e:
                last = e
                time.sleep(2 + attempt * 2)
        raise last


def g(path):
    if not P2M:
        raise RuntimeError('no P2M api key')
    for i in range(4):
        h = {'User-Agent': 'p8watch', 'Authorization': 'Bearer ' + p2m_token()}
        try:
            r = urllib.request.urlopen(
                urllib.request.Request(P2M_BASE + path, headers=h), timeout=120)
            return json.loads(r.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                _tok['v'] = None
                continue
            return {'__err': e.code, 'b': e.read().decode('utf-8', 'replace')[:200]}
        except Exception:
            time.sleep(5)
    return {'__err': 'retry'}


def api(path):
    req = urllib.request.Request(GH + path, headers={
        'Authorization': 'Bearer ' + PAT if PAT else 'none',
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'p8watch'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def api_file(name):
    d = api('/repos/%s/contents/%s' % (REPO, name))
    return json.loads(base64.b64decode(d['content']).decode())


def main():
    state = api_file('part8_state.json')
    parents = api_file('part8_grp_parents.json')
    active = state.get('active', '')
    done = state.get('done', [])
    print('part_8  active=%s  done=%d/25 (%s)' % (active, len(done), ','.join(done[-4:])))

    seen = set()
    for gname in [active] + [x for x in parents if x not in done][:2]:
        if gname in seen:
            continue
        seen.add(gname)
        tid = parents.get(gname, {}).get('tid')
        if not tid:
            continue
        try:
            st = g('/theorems/' + tid).get('status')
        except Exception as e:
            st = 'ERR:%r' % (e,)
        print('  parent %s: %s' % (gname, st))

    plan_name = 'chunk_plan_%s_p8.json' % active
    try:
        plan = api_file(plan_name)
    except Exception as e:
        print('  !! plan %s 读取失败: %r' % (plan_name, e))
        return 2
    ks = [k for k in plan if not k.startswith('__')]

    def st(k):
        try:
            return k, g('/theorems/' + plan[k]['tid']).get('status')
        except Exception:
            return k, 'ERR'

    with ThreadPoolExecutor(32) as ex:
        res = list(ex.map(st, ks))
    proved = sum(1 for _, s in res if s == 'Proved')
    print('  %s chunks: %d/%d Proved, %d Open'
          % (active, proved, len(ks), len(ks) - proved))

    now = time.time()
    prev = {}
    try:
        prev = json.load(open(SNAP))
    except Exception:
        pass
    stalled = False
    if prev.get('grp') == active and prev.get('ts') and now > prev['ts']:
        dt = (now - prev['ts']) / 60.0
        dp = proved - prev.get('proved', 0)
        print('  rate: +%d in %.0f min = %.1f chunk/min'
              % (dp, dt, dp / dt if dt else 0))
        if dp == 0 and dt > 50:
            print('  !! 1 小时内无进展')
            stalled = True

    runs = api('/repos/%s/actions/runs?per_page=30' % REPO).get('workflow_runs', [])
    act = [r for r in runs if r['status'] in ('in_progress', 'queued', 'pending', 'waiting')]
    print('  GH active runs: %d' % len(act))
    prof = queued = 0
    for r in act[:4]:
        print('    %s %s %s' % (r['name'], r['status'], r['created_at']))
        try:
            jobs = api('/repos/%s/actions/runs/%s/jobs?per_page=100'
                       % (REPO, r['id'])).get('jobs', [])
        except Exception:
            continue
        prof += sum(1 for j in jobs if j['status'] == 'in_progress')
        queued += sum(1 for j in jobs if j['status'] == 'queued')
    if act:
        print('    活跃 jobs: %d in_progress, %d queued' % (prof, queued))

    try:
        json.dump({'grp': active, 'proved': proved, 'ts': now}, open(SNAP, 'w'))
    except Exception as e:
        print('  (快照写入失败: %r)' % (e,))

    if stalled and not act:
        print('  => 链条停摆：无 active run 且无进展，需要人工介入')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
