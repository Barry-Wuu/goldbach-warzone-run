#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给某个 grp 的 part 建「link -> chunk(20 块)」子节点，并输出 chunk plan。

编号约定（与平台上已有的 chunk 节点一致）：
    link  sN  = blocks [GRPBASE + (N-1)*500, +500)
    chunk k = (N-1)*25 + j + 1   (j = 0..24, 每 chunk 20 块)
    chunk b0 = GRPBASE + (N-1)*500 + j*20

用法:
    P2M_API_KEY=xxx python p2m_bootstrap_link_chunks.py \
        --grp grp23 --part part_4 --base 53880000 --links 5-80 \
        --plan chunk_plan_grp23_24.json

    # 只补齐缺失的（已存在则跳过），并把 plan 合并进目标文件
"""
import argparse, json, os, re, sys, threading, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_ci_api as a

BASE = 'https://prove2.me/api/v1'
CHUNK = 20
NCHUNK = 25
LINK_BLOCKS = 500
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
SOURCE = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, '
          'Math. Comp. 70 (2001), 1745-1749, Section 2 (the segmented sieve)')
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
_lock = threading.Lock()


def log(*args):
    with _lock:
        print('[boot %s]' % time.strftime('%H:%M:%S'), *args, flush=True)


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
    h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + a.token(),
         'Content-Type': 'application/json'}
    for attempt in range(5):
        try:
            req = urllib.request.Request(BASE + '/submit-problem', data=body,
                                         method='POST', headers=h)
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            errs = r.get('errors') or []
            if errs and any('already exists' in e for e in errs):
                return 'ALREADY'
            jobs = r.get('jobs') or []
            if not jobs:
                time.sleep(3)
                continue
            jid = jobs[0].get('job_id')
            for _ in range(60):
                d = a.g('/publish-jobs/' + jid)
                st = d.get('status')
                if st == 'PUBLISHED':
                    return d.get('theorem_id')
                if st in ('FAILED', 'ERROR'):
                    log('  FAIL %s: %s' % (short_name, str(d.get('error_message', ''))[:160]))
                    return None
                time.sleep(4)
            return None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(15)
                continue
            log('  HTTP %d %s' % (e.code, str(e)[:80]))
            time.sleep(5)
        except Exception as e:
            log('  EXC %r' % (e,))
            time.sleep(5)
    return None


def find_existing(grp, part, k):
    q = '%s_%s_k%04d' % (part, grp, k)
    r = a.g('/theorems?q=' + q + '&limit=50')
    for t in (r.get('theorems', []) if isinstance(r, dict) else []):
        if re.search(r'range_1_%s_%s_k%04d$' % (part, grp, k), t.get('theorem_name', '')):
            return t.get('theorem_id')
    return None


def parse_links(spec):
    out = []
    for part in spec.split(','):
        part = part.strip()
        if '-' in part:
            a0, a1 = part.split('-')
            out.extend(range(int(a0), int(a1) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--base', type=int, required=True, help='该 part 的 s01 起始块号')
    ap.add_argument('--links', required=True, help='如 5-80')
    ap.add_argument('--plan', required=True, help='输出/合并的 plan 文件名')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--kbase', type=int, default=1,
                    help='chunk k 编号起点；平台预留了 k<=2000，必须 >2000')
    ap.add_argument('--limit', type=int, default=0,
                    help='本次最多新建多少个 chunk 节点（0=不限）')
    ap.add_argument('--only-missing', action='store_true', default=True)
    a_ = ap.parse_args()

    links = parse_links(a_.links)
    prefix = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s' % (
        a_.part, a_.grp)
    plan_path = os.path.join(WD, a_.plan)
    plan = {}
    if os.path.exists(plan_path):
        try:
            plan = json.load(open(plan_path))
        except Exception:
            plan = {}

    # k 编号：默认自然号 (s-1)*25+j+1；但平台把 k<=2000 的名字**预留给 zone 计划**
    # （submit-problem 报 already exists，实际节点并不存在），所以新节点要用
    # --kbase 指定的高位段（grp22 当年也是这么绕的：k3001+）。
    kbase = a_.kbase
    tasks = []
    for s in links:
        for j in range(NCHUNK):
            k = kbase + (s - 1) * NCHUNK + j
            b0 = a_.base + (s - 1) * LINK_BLOCKS + j * CHUNK
            tasks.append((s, k, b0))
    # 只做还没建过的（plan 里有的跳过）
    fresh = [t for t in tasks
             if ('%s_%s_k%04d' % (a_.grp, a_.part.replace('part_', 'p'), t[1])) not in plan]
    if a_.limit:
        fresh = fresh[:a_.limit]
    tasks = fresh
    log('%s %s：link %d 个 -> chunk %d 个' % (a_.grp, a_.part, len(links), len(tasks)))

    done = [0]
    failed = []

    def one(task):
        s, k, b0 = task
        key = '%s_%s_k%04d' % (a_.grp, a_.part.replace('part_', 'p'), k)
        if key in plan:
            # plan 里已有（上一轮建好的）-> 跳过，保证脚本可重复跑
            return key
        tname = 'k%04d' % k
        name = prefix + '_' + tname
        full_short = name.split('.', 1)[1]
        tid = None
        existing = find_existing(a_.grp, a_.part, k)
        if existing:
            tid = existing
            st = 'exists'
        else:
            tid = submit_one(name, full_short, b0, b0 + CHUNK,
                             'Segmented sieve witnesses, blocks %d-%d (%s %s chunk %d, link s%02d)'
                             % (b0, b0 + CHUNK - 1, a_.grp, a_.part, k, s))
            st = 'new' if tid and tid != 'ALREADY' else str(tid)
        with _lock:
            done[0] += 1
            if tid and tid not in ('ALREADY', 'None'):
                plan[key] = {'tid': tid, 'b0': b0, 'link': 's%02d' % s,
                             'grp': a_.grp, 'part': a_.part}
            else:
                failed.append((key, st))
            # 每完成一个就落盘（原子写）：计划文件是 CI 的唯一输入，
            # 中途被杀也不能丢进度。
            tmp = plan_path + '.tmp'
            json.dump(plan, open(tmp, 'w'), indent=1)
            os.replace(tmp, plan_path)
            if done[0] % 10 == 0 or st not in ('exists', 'new'):
                log('%s %d/%d' % (key, done[0], len(tasks)))
        return key

    with ThreadPoolExecutor(max_workers=a_.workers) as ex:
        futs = [ex.submit(one, t) for t in tasks]
        for f in as_completed(futs):
            try:
                f.result()
            except Exception as e:
                log('  task EXC %r' % (e,))
    json.dump(plan, open(plan_path, 'w'), indent=1)
    log('完成：plan %d 条，失败 %d -> %s' % (len(plan), len(failed), plan_path))
    if failed:
        log('失败样例: %s' % failed[:10])


if __name__ == '__main__':
    main()
