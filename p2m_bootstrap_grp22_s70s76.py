#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp22 part_4 开 link s70/s76 的 chunk 子节点 bootstrap（20 块一节点）。

s70 = blocks 53874500-53874999 -> k1726..k1750 (25 chunk)
s76 = blocks 53877500-53877999 -> k1876..k1900 (25 chunk)
父 link 节点 tid:
  s70 29a0ecdb-35c0-5248-b24f-c178c9f99a8b
  s76 a95a420f-4901-5133-8974-2d1c682c45d8

用法:
  P2M_API_KEY=xxx python p2m_bootstrap_grp22_s70s76.py chunks   # 建 50 chunk 节点 + chunk_plan
  P2M_API_KEY=xxx python p2m_bootstrap_grp22_s70s76.py status   # 查 chunk 状态
"""
import json, os, sys, time, urllib.request, urllib.error, threading, re
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2m_ci_api as a

BASE = 'https://prove2.me/api/v1'
PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp22'
GRPBASE = 53840000
CHUNK = 20
WD = os.path.dirname(os.path.abspath(__file__))
IDS_FILE = os.path.join(WD, 'grp22_s70s76_chunk_ids.json')
PLAN_FILE = os.path.join(WD, 'chunk_plan_grp22_s70s76.json')
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
SOURCE = 'J. Richstein, Verifying the Goldbach conjecture up to 4e14, Section 2 (segmented sieve)'
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
MAX_WORKERS = int(os.environ.get('P2M_BOOT_WORKERS', '12'))
# (s 编号, 起始 k 编号): 原始 k1726/k1876 已被占用且索引滞后拿不到 tid，
# 改用全新段 k3001..k3050（25+25），避开 ALREADY，能稳定拿到 tid。
# 每 chunk 20 块，区间仍精确对应 s70 (53874500-53874999) 与 s76 (53877500-53877999)。
TARGETS = [(70, 3001), (76, 3026)]
NCHUNK = 25
_lock = threading.Lock()


def log(*args):
    with _lock:
        print('[%s]' % time.strftime('%H:%M:%S'), *args, flush=True)


def stmt_of(short_name, lo, hi):
    return ('namespace Richstein2001\n'
            'theorem %s (b : Nat) (hb : b < 400000001)\n'
            '    (hlo : %d <= b) (hhi : b < %d) :\n'
            '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))\n'
            '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->\n'
            '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\\n'
            '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)\n'
            '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\\n'
            '          n = p + q := by sorry\nend Richstein2001') % (short_name, lo, hi)


def submit_one(name, short_name, lo, hi, title):
    payload = {
        'theorem_name': name,
        'theorem_title': title,
        'formal_statement': stmt_of(short_name, lo, hi),
        'preamble': PREAMBLE,
        'natural_language_statement':
            'For every even integer n in the block range with %d <= b < %d, '
            'there exist a prime p <= 5569 and a sieve survivor q such that n = p + q.' % (lo, hi),
        'source': SOURCE, 'tags': TAGS,
    }
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + a.token(), 'Content-Type': 'application/json'}
    for attempt in range(4):
        try:
            req = urllib.request.Request(BASE + '/submit-problem', data=body, method='POST', headers=h)
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            errs = r.get('errors') or []
            if errs and any('already exists' in e for e in errs):
                return 'ALREADY'
            jobs = r.get('jobs') or []
            if not jobs:
                time.sleep(3); continue
            jid = jobs[0].get('job_id')
            for _ in range(40):
                d = a.g('/publish-jobs/' + jid)
                st = d.get('status')
                if st == 'PUBLISHED':
                    return d.get('theorem_id')
                if st in ('FAILED', 'ERROR'):
                    log('  FAIL %s: %s' % (short_name, str(d.get('error_message', ''))[:150]))
                    return None
                time.sleep(4)
            return None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10); continue
            time.sleep(3)
        except Exception:
            time.sleep(3)
    return None


def find_existing(k):
    """已经建过的 chunk：按 k 编号搜 part_4_grp22 精确名字，返回 tid 或 None。"""
    q = 'part_4_grp22_k%04d' % k
    r = a.g('/theorems?q=' + q + '&limit=50')
    ths = r.get('theorems', []) if isinstance(r, dict) else []
    for t in ths:
        if re.search(r'range_1_part_4_grp22_k%04d$' % k, t.get('theorem_name', '')):
            return t.get('theorem_id')
    return None


def load_json(path, default):
    if os.path.exists(path):
        try: return json.load(open(path))
        except Exception: pass
    return default


def save_json(path, data):
    json.dump(data, open(path, 'w'), ensure_ascii=False, indent=1)


def b0_of(s, j):
    """s70 -> 53874500 + j*20；s76 -> 53877500 + j*20。与 k 编号解耦。"""
    return GRPBASE + (s - 1) * NCHUNK * CHUNK + j * CHUNK


def all_tasks():
    tasks = []
    for s, k0 in TARGETS:
        for j in range(NCHUNK):
            k = k0 + j
            b0 = b0_of(s, j)
            tasks.append((s, k, b0, b0 + CHUNK))
    return tasks


def cmd_chunks():
    ids = load_json(IDS_FILE, {})
    tasks = [t for t in all_tasks() if str(t[1]) not in ids]
    log('待建 chunk %d（已有 %d）' % (len(tasks), len(ids)))
    done = [0]

    def one(task):
        s, k, lo, hi = task
        existing = find_existing(k)
        if existing:
            return k, existing, 'exists'
        tname = 'k%04d' % k
        name = PREFIX + '_' + tname
        # statement 里的 theorem 名必须是完整短名（namespace 之后全部），否则平台编译报 Unknown constant
        full_short = name.split('.', 1)[1]
        tid = submit_one(name, full_short, lo, hi,
                         'Segmented sieve witnesses, blocks %d-%d (grp22 part4 chunk %d, link s%02d)' % (lo, hi - 1, k, s))
        return k, tid, 'new' if tid and tid != 'ALREADY' else str(tid)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(one, t): t for t in tasks}
        for f in as_completed(futs):
            k, tid, st = f.result()
            done[0] += 1
            if tid and tid not in ('ALREADY', 'None', None):
                ids[str(k)] = tid
            if done[0] % 10 == 0 or st not in ('exists', 'new'):
                log('k%04d: %s (%d/%d)' % (k, st, done[0], len(tasks)))
                save_json(IDS_FILE, ids)
    save_json(IDS_FILE, ids)
    # 生成 chunk_plan（pipeline/worker 用），key = grp22_kNNNN
    plan = {}
    for s, k0 in TARGETS:
        for j in range(NCHUNK):
            k = k0 + j
            tid = ids.get(str(k))
            if not tid:
                continue
            plan['grp22_k%04d' % k] = {'tid': tid, 'b0': b0_of(s, j), 'link': 's%02d' % s}
    save_json(PLAN_FILE, plan)
    log('chunk ids %d, plan %d -> %s' % (len(ids), len(plan), PLAN_FILE))


def cmd_status():
    ids = load_json(IDS_FILE, {})
    plan = load_json(PLAN_FILE, {})
    log('chunk ids %d, plan %d' % (len(ids), len(plan)))
    from collections import Counter
    keys = list(plan)
    def st(k):
        try: return a.g('/theorems/' + plan[k]['tid']).get('status')
        except Exception: return 'ERR'
    with ThreadPoolExecutor(20) as ex:
        res = list(ex.map(st, keys))
    c = Counter(res)
    log('状态: %s' % dict(c))
    op = [k for k, s in zip(keys, res) if s != 'Proved']
    log('未证 chunk %d: %s' % (len(op), op[:20]))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'chunks': cmd_chunks, 'status': cmd_status}[cmd]()
