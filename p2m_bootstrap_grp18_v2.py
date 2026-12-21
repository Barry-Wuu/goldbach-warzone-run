#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp18 part_4 bootstrap v2: 修复原脚本占位符 bug, 用 v2 link 名避开幽灵占位。

父定理: Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp18
  覆盖 53680000-53399999 (40000 块)
  结构: 20 link × 100 chunk × 20 块
  link 名: s01v2..s20v2 (原 s01..s20 被幽灵占位)
  chunk 名: k0001b..k2000b (干净, 与 grp17-p4 一致)

用法:
  P2M_API_KEY=xxx python p2m_bootstrap_grp18_v2.py links    # 只建 20 link
  P2M_API_KEY=xxx python p2m_bootstrap_grp18_v2.py chunks   # 建 2000 chunk (并发)
  P2M_API_KEY=xxx python p2m_bootstrap_grp18_v2.py parent   # 提交父归约
  P2M_API_KEY=xxx python p2m_bootstrap_grp18_v2.py status   # 统计当前进度
"""
import json, os, sys, time, urllib.request, urllib.error, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p2m_ci_api as a

BASE = 'https://prove2.me/api/v1'
PARENT_TID = '5b710401-0a34-511a-a0f7-28e25ea41081'
PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp18'
GRPBASE = 53680000
NLINK = 20
NCHUNK = 100
LINK_BLOCKS = 2000
CHUNK = 20
WD = os.path.dirname(os.path.abspath(__file__))
LINKS_FILE = os.path.join(WD, 'grp18_open_links_p4.json')
IDS_FILE = os.path.join(WD, 'all_grp18_ids_p4.json')
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
SOURCE = 'J. Richstein, Verifying the Goldbach conjecture up to 4e14, Section 2 (segmented sieve)'
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
MAX_WORKERS = int(os.environ.get('P2M_BOOT_WORKERS', '12'))

_lock = threading.Lock()

def log(*args):
    with _lock:
        print('[%s]' % time.strftime('%H:%M:%S'), *args, flush=True)

def stmt_of(short_name, lo, hi):
    """生成 statement。short_name 不带 namespace 前缀。"""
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
    """提交单个问题, 返回 tid 或 None。带 already-exists 处理。
    short_name 若不含分段前缀，自动从 name 去掉 namespace 补全。"""
    if short_name.startswith('s') or short_name.startswith('k'):
        # label/key 形式 (s02v2 / k0001b) -> 补全 PREFIX 的短名部分
        short_name = name.split('.', 1)[1] if '.' in name else short_name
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
                # 名字被占: 直接按 tid GET 尝试 (可能已建), 否则查 publish-jobs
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
                    log('  FAIL %s: %s' % (short_name, str(d.get('error_message',''))[:150]))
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

def load_json(path, default):
    if os.path.exists(path):
        try: return json.load(open(path))
        except: pass
    return default

def save_json(path, data):
    tmp = path + '.tmp'
    json.dump(data, open(tmp,'w'), indent=1)
    os.replace(tmp, path)

def cmd_status():
    links = load_json(LINKS_FILE, {})
    ids = load_json(IDS_FILE, {})
    print('link 文件: %d (sXXv2)' % len(links))
    print('chunk 文件: %d (kXXXXb)' % len(ids))
    print('目标: 20 link + 2000 chunk')

def cmd_links():
    links = load_json(LINKS_FILE, {})
    def one(i):
        label = 's%02dv2' % i
        if label in links and links[label].get('tid'):
            return label, links[label], 'cached'
        lo = GRPBASE + (i-1)*LINK_BLOCKS
        hi = lo + LINK_BLOCKS
        name = PREFIX + '_' + label
        tid = submit_one(name, label, lo, hi, 'Segmented sieve witnesses, blocks %d-%d (grp18 link %d)'%(lo,hi-1,i))
        if tid == 'ALREADY':
            return label, None, 'already'
        if tid:
            return label, {'name': name, 'tid': tid, 'status': 'Open'}, 'created'
        return label, None, 'failed'
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(one, i): i for i in range(1, NLINK+1)}
        for f in as_completed(futs):
            label, rec, st = f.result()
            if rec:
                links[label] = rec
            log('link %s: %s' % (label, st))
            save_json(LINKS_FILE, links)
    log('links total: %d' % len(links))

def cmd_chunks():
    links = load_json(LINKS_FILE, {})
    ids = load_json(IDS_FILE, {})
    if not links or len(links) < NLINK:
        log('WARN: link 不足 %d, 先跑 links' % len(links))
    tasks = []
    for i in range(1, NLINK+1):
        for j in range(1, NCHUNK+1):
            k = (i-1)*NCHUNK + j
            # ids key 用 0001b 格式（与 grp17_p4 一致）：dispatch 的 int(k.rstrip('b'))
            # 期望纯数字+b，带 k 前缀会 int('k0001') 崩溃。theorem 名里的 k 由 prep 加。
            key = '%04db' % k
            if key in ids and ids[key]:
                continue
            lo = GRPBASE + (i-1)*LINK_BLOCKS + (j-1)*CHUNK
            hi = lo + CHUNK
            tasks.append((key, k, lo, hi))
    log('待建 chunk: %d (已有 %d)' % (len(tasks), len(ids)))
    done = [0]
    def one(task):
        key, k, lo, hi = task
        # 定理名必须带 k 前缀（k0001b）：Lean theorem 名不能以数字开头，
        # 否则 "unexpected token; expected identifier" CE。ids key 仍是 0001b。
        tname = 'k' + key
        name = PREFIX + '_' + tname
        tid = submit_one(name, tname, lo, hi, 'Segmented sieve witnesses, blocks %d-%d (grp18 chunk %d)'%(lo,hi-1,k))
        if tid and tid != 'ALREADY':
            with _lock:
                ids[key] = tid
            return key, 'ok'
        return key, str(tid)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(one, t): t for t in tasks}
        for f in as_completed(futs):
            key, st = f.result()
            done[0] += 1
            if done[0] % 25 == 0 or st != 'ok':
                log('chunk %s: %s (%d/%d)' % (key, st, done[0], len(tasks)))
                save_json(IDS_FILE, ids)
    save_json(IDS_FILE, ids)
    log('chunks total: %d' % len(ids))

def cmd_parent():
    links = load_json(LINKS_FILE, {})
    if len(links) != NLINK:
        log('link 不足: %d/%d' % (len(links), NLINK)); return
    import p2m_parent_proof as pp
    # 生成 links-file 格式 {key:{name,tid,status}}
    lf = os.path.join(WD, 'grp18_link_nodes_p4.json')
    save_json(lf, links)
    os.system('cd %s && P2M_API_KEY=%s python p2m_parent_proof.py --parent-tid %s --links-file %s --submit --force' % (
        WD, a.token(), PARENT_TID, lf))

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    {'status': cmd_status, 'links': cmd_links, 'chunks': cmd_chunks, 'parent': cmd_parent}[cmd]()
