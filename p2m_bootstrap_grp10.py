#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp10 part_4 bootstrap: 创建 20 link + 2000 chunk 节点，提交父归约 sketch。

父定理: Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp10
  覆盖 53360000-53399999 (40000 块)
  结构: 20 link × 100 chunk × 20 块 (与 grp17-p4 相同)

用法: P2M_API_KEY=xxx python p2m_bootstrap_grp10.py [--chunks-per-link 5]
  --chunks-per-link: 每个 link 先建多少 chunk (默认 100, 测试时设小值)
"""
import argparse, json, os, re, sys, time, uuid, urllib.request, urllib.error

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post, token

BASE = 'https://prove2.me/api/v1'
PARENT_TID = '276bfcb9-40d4-527b-8b31-de7caf34634d'
GRP = 'grp10'
PART = 'part_4'
GRPBASE = 53360000
NLINK = 20
NCHUNK = 100
LINK_BLOCKS = 2000
CHUNK = 20
PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s' % (PART, GRP)

def log(*a):
    print('[bootstrap %s]' % time.strftime('%H:%M:%S'), *a, flush=True)

def submit_problem(name, title, statement, preamble, nls):
    """创建 Open 问题节点，返回 theorem_id（异步轮询 publish job）。"""
    payload = {
        'theorem_name': name,
        'theorem_title': title,
        'formal_statement': statement,
        'preamble': preamble,
        'natural_language_statement': nls,
        'source': 'J. Richstein, Verifying the Goldbach conjecture up to 4e14, Section 2 (segmented sieve)',
        'tags': ['computational-number-theory', 'goldbach', 'richstein', 'sieve'],
    }
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
         'Content-Type': 'application/json'}
    for attempt in range(5):
        try:
            req = urllib.request.Request(BASE + '/submit-problem', data=body, method='POST', headers=h)
            r = json.loads(urllib.request.urlopen(req, timeout=120).read())
            # API returns 200 with errors[] when theorem already exists
            errs = r.get('errors') or []
            if any('already exists' in e for e in errs):
                log('  %s already exists, searching...' % name)
                return find_tid(name)
            # Async: poll publish job until PUBLISHED
            job_id = (r.get('jobs') or [{}])[0].get('job_id') if r.get('jobs') else None
            if not job_id:
                # Maybe already has theorem_id directly
                if r.get('theorem_id'):
                    return r['theorem_id']
                log('  no job_id in response: %s' % str(r)[:200])
                time.sleep(5)
                continue
            # Poll job
            for _ in range(30):
                time.sleep(5)
                jr = g('/publish-jobs/%s' % job_id)
                st = jr.get('status')
                if st == 'PUBLISHED':
                    return jr.get('theorem_id')
                if st in ('FAILED', 'ERROR'):
                    log('  publish job %s -> %s' % (job_id, st))
                    return None
            log('  publish job %s timeout' % job_id)
            return None
        except urllib.error.HTTPError as e:
            if e.code == 409:
                log('  %s already exists, searching...' % name)
                return find_tid(name)
            time.sleep(5)
        except Exception:
            time.sleep(5)
    return None

def find_tid(name):
    """按名字搜索 theorem_id。"""
    import urllib.parse
    m = re.search(r'_(s\d+[a-z]?|k\d+[a-z]?)$', name)
    label = m.group(1) if m else name[-20:]
    for q in [label, name]:
        for off in (0, 100, 200):
            try:
                r = g('/theorems?limit=100&offset=%d&view=compact&q=%s' % (off, urllib.parse.quote(q)))
                if '__err' in r:
                    log('  find_tid g() error: %s' % r['__err'])
                    continue
                for t in r.get('theorems', []):
                    if t.get('theorem_name') == name:
                        return t['theorem_id']
            except Exception as e:
                log('  find_tid exception: %r' % e)
    log('  find_tid FAILED for %s (label=%s)' % (name, label))
    return None

def link_statement(lo, hi):
    return ('namespace Richstein2001\n'
            'theorem %s (b : Nat) (hb : b < 400000001)\n'
            '    (hlo : %d <= b) (hhi : b < %d) :\n'
            '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))\n'
            '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->\n'
            '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\\n'
            '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)\n'
            '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\\n'
            '          n = p + q := by sorry\n'
            'end Richstein2001') % (name_of('s', lo, hi), lo, hi)

def name_of(prefix, lo, hi):
    return '%s_%s' % (PREFIX, prefix)

def chunk_name(link_num, chunk_num):
    """k 编号: 全局 1-2000, 4 位补零, 带 b 后缀 (与 grp17-p4 一致)。"""
    global_k = (link_num - 1) * NCHUNK + chunk_num
    return '%s_k%04db' % (PREFIX, global_k)

def chunk_statement(lo, hi):
    return ('namespace Richstein2001\n'
            'theorem %s (b : Nat) (hb : b < 400000001)\n'
            '    (hlo : %d <= b) (hhi : b < %d) :\n'
            '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))\n'
            '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->\n'
            '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\\n'
            '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)\n'
            '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\\n'
            '          n = p + q := by sorry\n'
            'end Richstein2001')

PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chunks-per-link', type=int, default=NCHUNK)
    a = ap.parse_args()
    cpl = a.chunks_per_link

    # 1. Create links
    links = {}
    for i in range(1, NLINK + 1):
        lo = GRPBASE + (i - 1) * LINK_BLOCKS
        hi = lo + LINK_BLOCKS
        label = 's%02d' % i
        name = '%s_%s' % (PREFIX, label)
        log('link %s: blocks [%d, %d)' % (label, lo, hi))
        tid = find_tid(name)
        if not tid:
            tid = submit_problem(name, 'Segmented sieve witnesses, blocks %d-%d (grp10 link %d of %d)' % (lo, hi - 1, i, NLINK),
                               link_statement(lo, hi).replace('%s_%s' % (PREFIX, label), name), PREAMBLE,
                               'For every even integer $n$ in the block range $[10^6 b, 10^6(b+1))$ with $%d \\le b < %d$, there exist a prime $p \\le 5569$ and a sieve survivor $q$ such that $n = p + q$.' % (lo, hi))
        if tid:
            links[label] = {'name': name, 'tid': tid, 'status': 'Open'}
            log('  -> %s' % tid)
        else:
            log('  FAILED')

    # Save links file
    links_path = os.path.join(WD, 'grp10_open_links_p4.json')
    json.dump(links, open(links_path, 'w'), indent=1)
    log('links written: %d -> %s' % (len(links), links_path))

    # 2. Create chunks for each link
    ids = {}
    for i in range(1, NLINK + 1):
        label = 's%02d' % i
        if label not in links:
            continue
        link_lo = GRPBASE + (i - 1) * LINK_BLOCKS
        for j in range(1, min(cpl + 1, NCHUNK + 1)):
            cname = chunk_name(i, j)
            lo = link_lo + (j - 1) * CHUNK
            hi = lo + CHUNK
            tid = find_tid(cname)
            if not tid:
                # Use chunk_statement with proper name
                stmt = chunk_statement(lo, hi).replace('theorem ', 'theorem %s ' % cname, 1)
                tid = submit_problem(cname,
                    'Segmented sieve witnesses, blocks %d-%d (grp10 chunk %d of %d)' % (lo, hi - 1, (i-1)*NCHUNK+j, NLINK*NCHUNK),
                    stmt, PREAMBLE,
                    'For every even integer $n$ in the block range $[10^6 b, 10^6(b+1))$ with $%d \\le b < %d$, there exist a prime $p \\le 5569$ and a sieve survivor $q$ such that $n = p + q$.' % (lo, hi))
            if tid:
                k = '%04db' % ((i - 1) * NCHUNK + j)
                ids[k] = tid
            else:
                log('  chunk FAILED: %s' % cname)
        log('link %s: %d chunks created' % (label, len([k for k in ids if k.startswith('%04d' % ((i-1)*NCHUNK+1))])))

    # Save ids file
    ids_path = os.path.join(WD, 'all_grp10_ids_p4.json')
    json.dump(ids, open(ids_path, 'w'), indent=1)
    log('ids written: %d -> %s' % (len(ids), ids_path))

    # 3. Submit parent sketch (reduction importing all links)
    if len(links) == NLINK:
        log('submitting parent sketch...')
        sketch = generate_parent_sketch(links)
        sketch_path = os.path.join(WD, 'p2m_parent_grp10_p4.lean')
        open(sketch_path, 'w').write(sketch)
        log('parent sketch: %s (%d bytes)' % (sketch_path, os.path.getsize(sketch_path)))
        # Submit via parent_proof
        os.system('P2M_API_KEY=%s python %s --parent-tid %s --links-file %s --submit --force' % (
            os.environ.get('P2M_API_KEY', ''), os.path.join(WD, 'p2m_parent_proof.py'),
            PARENT_TID, links_path))

    log('bootstrap complete')

def generate_parent_sketch(links):
    """Generate parent reduction proof importing all 20 links."""
    L = []
    L.append('import Definitions.Def_GoldbachSieve')
    L.append('import Mathlib.Algebra.Ring.Parity')
    for lab in sorted(links.keys()):
        mod = 'Theorems.Thm_' + links[lab]['name'].replace('.', '_')
        L.append('import ' + mod)
    L.append('')
    L.append('theorem solution (b : Nat) (hb : b < 400000001)')
    L.append('    (hlo : %d <= b) (hhi : b < %d) :' % (GRPBASE, GRPBASE + NLINK * LINK_BLOCKS))
    L.append('    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))')
    L.append('      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->')
    L.append('      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\')
    L.append('        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)')
    L.append('          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\')
    L.append('          n = p + q := by')
    # Balanced binary case split
    sorted_links = [links[k] for k in sorted(links.keys())]
    emit_case(L, sorted_links, 0, len(sorted_links) - 1, 0)
    L.append('')
    return '\n'.join(L)

def emit_case(L, links, a, b, level):
    ind = '  ' * max(1, level)
    bul = '' if level == 0 else '· '
    if a == b:
        L.append(ind + bul + 'exact %s b hb (by omega) (by omega)' % links[a]['name'])
        return
    mid = (a + b) // 2
    bound = GRPBASE + (mid + 1) * LINK_BLOCKS
    L.append(ind + bul + 'rcases Nat.lt_or_ge b %d with h%d | h%d' % (bound, mid, mid))
    emit_case(L, links, a, mid, level + 1)
    emit_case(L, links, mid + 1, b, level + 1)

if __name__ == '__main__':
    main()