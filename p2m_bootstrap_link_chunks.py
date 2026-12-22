#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给某个 grp 的 part 建「link -> chunk(20 块)」子节点，并输出 chunk plan。

编号约定：
    link  sN  = blocks [BASE + (N-1)*500, +500)
    chunk k = kbase + (s-1)*25 + j   (j = 0..24, 每 chunk 20 块)
    chunk b0 = BASE + (s-1)*500 + j*20

为什么 kbase 必须是高位段：
    平台把 part_4 的官方 chunk 名 k<=2000 **预留给 zone 计划**——submit-problem
    报 "already exists"，但节点根本不存在。所以 Open link 的 chunk 只能另起段
    （grp22 当年用 k3001+，这里同理）。--kbase auto 会先扫平台已有的 part_4
    chunk k 段，取 max+1000，避免撞名。

为什么在飞作业要限流：
    publish 是并行的（实测 16 并发 54.7 s 建 16 个），但在飞太多时平台
    publisher 排队，最后几个会拖到好几分钟。所以这里用固定大小的 worker 池
    当作在飞闸门（--inflight），POST 很快、轮询很慢，池子大小就是并发上限。

用法:
    P2M_API_KEY=xxx python p2m_bootstrap_link_chunks.py \\
        --grp grp23 --part part_4 --base 53880000 \\
        --only-open --plan chunk_plan_grp23.json
"""
import argparse, json, os, re, sys, threading, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_ci_api as a

BASE_URL = 'https://prove2.me/api/v1'
CHUNK = 20
NCHUNK = 25
LINK_BLOCKS = 500
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
SOURCE = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, '
          'Math. Comp. 70 (2001), 1745-1749, Section 2 (the segmented sieve)')
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
# 必须是 RLock：one() 在持有 _lock 时会调用 log()，log() 内部又 with _lock。
# 普通 Lock 在同线程重入 = 自死锁（每完成第 10 个任务就把整个进程锁死，
# 这就是之前「建节点只有 2.4 个/分钟」的假象来源）。
_lock = threading.RLock()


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


def bounds_of(tid):
    st = a.g('/theorems/' + tid).get('formal_statement') or ''
    m = re.search(r'hlo : (\d+) <= b', st)
    m2 = re.search(r'hhi : b < (\d+)', st)
    if not (m and m2):
        return (None, None)
    return (int(m.group(1)), int(m2.group(1)))


def find_existing_short(grp, part, k):
    """备用查询：平台分词搜索对 'part_4_grp12_k25570' 这种长 token 有时不敏感，
    用短的 'grp12_k25570' 再试一次。"""
    r = a.g('/theorems?q=%s_k%04d&limit=50' % (grp, k))
    want = 'range_1_%s_%s_k%04d' % (part, grp, k)
    for t in (r.get('theorems', []) if isinstance(r, dict) else []):
        if t.get('theorem_name', '').endswith('_' + want):
            return t.get('theorem_id')
    return None


def find_existing(grp, part, k, suffix=None):
    """按**全名精确匹配**找已存在的节点（平台搜索是分词的，会串到别的 part）。

    suffix 形如 'k0123' / 's07'；不给则按 chunk 处理。
    """
    suf = suffix or ('k%04d' % k)
    q = 'part_%s_%s_%s' % (part.replace('part_', ''), grp, suf)
    r = a.g('/theorems?q=%s&limit=50' % q)
    want = 'range_1_%s_%s_%s' % (part, grp, suf)
    for t in (r.get('theorems', []) if isinstance(r, dict) else []):
        nm = t.get('theorem_name', '')
        if nm.endswith('_' + want):
            return t.get('theorem_id')
    return None


def scan_existing_k(grp, part):
    """扫平台：该 grp/part 下**已经存在**的 chunk 节点用的 k 段。"""
    pat = re.compile(r'range_1_' + part + r'_' + grp + r'_k(\d+)$')
    total = a.g('/theorems?q=%s&limit=200&offset=0&view=compact' % grp).get('total') or 0
    ks = set()
    offs = list(range(0, total, 200))

    def page(off):
        return a.g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (grp, off))

    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, offs):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    ks.add(int(m.group(1)))
    return sorted(ks)


def scan_existing_map(grp, part):
    """权威扫描：把该 part 已存在的 chunk 节点建成 {k: tid} 映射。

    为什么需要：平台的**检索索引**会滞后好几分钟，而 zone 计划与我们并发发布
    同名 chunk 时，submit 报 already exists 但按名字回查 90s 都查不到，
    于是误判成「建不出来」。/theorems?q= + offset 分页不受索引影响，扫一遍即可。
    """
    pat = re.compile(r'range_1_' + part + r'_' + grp + r'_k([0-9]+)$')
    total = a.g('/theorems?q=%s&limit=200&offset=0&view=compact' % grp).get('total') or 0
    out = {}

    def page(off):
        return a.g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (grp, off))

    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, range(0, total, 200)):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    out[int(m.group(1))] = t.get('theorem_id')
    return out


def scan_links(grp, part):
    pat = re.compile(r'range_1_' + part + r'_' + grp + r'_s(\d+)$')
    out = {}

    def page(off):
        return a.g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (grp, off))

    total = a.g('/theorems?q=%s&limit=200&offset=0&view=compact' % grp).get('total') or 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, range(0, total, 200)):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    out[int(m.group(1))] = (t.get('theorem_id'), t.get('status'))
    return out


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
            req = urllib.request.Request(BASE_URL + '/submit-problem', data=body,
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
            for _ in range(90):
                d = a.g('/publish-jobs/' + jid)
                st = d.get('status')
                if st == 'PUBLISHED':
                    return d.get('theorem_id')
                if st in ('FAILED', 'ERROR'):
                    log('  FAIL %s: %s' % (short_name, str(d.get('error_message', ''))[:160]))
                    return None
                if '__err' in d:
                    time.sleep(5)
                else:
                    time.sleep(3)
            return None
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10)
                continue
            log('  HTTP %d %s' % (e.code, str(e)[:80]))
            time.sleep(5)
        except Exception as e:
            log('  EXC %r' % (e,))
            time.sleep(5)
    return None


def parse_links(spec):
    out = []
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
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
    ap.add_argument('--links', default='', help='如 5-80（留空则配合 --only-open）')
    ap.add_argument('--only-open', action='store_true',
                    help='只处理平台上还没 Proved 的 link')
    ap.add_argument('--plan', required=True)
    ap.add_argument('--inflight', type=int, default=10,
                    help='在飞 publish 作业上限（= worker 池大小）')
    ap.add_argument('--kbase', default='auto',
                    help='chunk k 编号起点；auto = 平台已有 max k + 1000')
    ap.add_argument('--limit', type=int, default=0, help='本次最多新建多少个')
    ap.add_argument('--with-links', action='store_true',
                    help='先建 link 节点（每个 link 覆盖 500 块），再建 chunk')
    ap.add_argument('--alt-kbase', type=int, default=20000,
                    help='幽灵预留名（submit 报 already exists 但节点不存在）的备用 k 段起点')
    a_ = ap.parse_args()

    links = parse_links(a_.links)
    if a_.only_open or not links:
        st_map = scan_links(a_.grp, a_.part)
        openl = sorted(s for s, v in st_map.items() if v[1] != 'Proved')
        log('%s %s：link %d 个，未 Proved %d 个 -> %s'
            % (a_.grp, a_.part, len(st_map), len(openl), openl[:40]))
        if links:
            links = [s for s in links if s in openl]
        else:
            links = openl

    # kbase 必须**跨次运行稳定**：否则每跑一次就换一个新段，重复造同一批
    # (link, j) 的节点。持久化到 <plan>.meta.json。
    meta_path = os.path.join(WD, a_.plan + '.meta.json')
    meta = {}
    if os.path.exists(meta_path):
        try:
            meta = json.load(open(meta_path, encoding='utf-8'))
        except Exception:
            meta = {}
    if meta.get('kbase'):
        kbase = int(meta['kbase'])
        log('沿用 plan 已固定的 kbase=%d' % kbase)
    elif a_.kbase == 'auto':
        used = scan_existing_k(a_.grp, a_.part)
        kbase = (max(used) + 1001) if used else 20001
        log('已有 chunk k 段：%s ... -> kbase=%d' % (used[-3:] if used else [], kbase))
    else:
        kbase = int(a_.kbase)
    meta.update({'kbase': kbase, 'base': a_.base, 'grp': a_.grp, 'part': a_.part})
    json.dump(meta, open(meta_path + '.tmp', 'w', encoding='utf-8'), indent=1)
    os.replace(meta_path + '.tmp', meta_path)

    prefix = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_%s_%s' % (
        a_.part, a_.grp)
    plan_path = os.path.join(WD, a_.plan)
    plan = {}
    if os.path.exists(plan_path):
        try:
            plan = json.load(open(plan_path, encoding='utf-8'))
        except Exception:
            plan = {}

    done = [0]
    failed = []
    link_tids = {}

    # 权威扫描建映射：避免被滞后的检索索引误判成「已存在」
    EXIST = scan_existing_map(a_.grp, a_.part)
    log('权威扫描：%s %s 已有 %d 个 chunk 节点' % (a_.grp, a_.part, len(EXIST)))

    if a_.with_links:
        # link 节点（500 块）先行：chunk 是它的子节点，先建父再建子
        ltasks = [(s, a_.base + (s - 1) * LINK_BLOCKS) for s in links]
        ldone = [0]

        def one_link(t):
            s, blo = t
            suf = 's%02d' % s
            nm = prefix + '_' + suf
            short = nm.split('.', 1)[1]
            tid = find_existing(a_.grp, a_.part, s, suffix=suf)
            if not tid:
                tid = submit_one(nm, short, blo, blo + LINK_BLOCKS,
                                 'Segmented sieve witnesses, blocks %d-%d (%s link %d of 80)'
                                 % (blo, blo + LINK_BLOCKS - 1, a_.grp, s))
                if tid == 'ALREADY':
                    tid = None
                    for _ in range(18):
                        tid = find_existing(a_.grp, a_.part, s, suffix=suf)
                        if tid:
                            break
                        time.sleep(5)
            with _lock:
                ldone[0] += 1
                if tid:
                    link_tids['s%02d' % s] = tid
                else:
                    failed.append(('link s%02d' % s, 'link-fail'))
                if ldone[0] % 10 == 0 or not tid:
                    log('  link %s %s (%d/%d)' % (suf, 'ok' if tid else 'FAIL', ldone[0], len(ltasks)))
            return tid

        with ThreadPoolExecutor(max_workers=min(a_.inflight, 12)) as ex:
            list(ex.map(one_link, ltasks))
        log('link 节点建完：%d/%d' % (len(link_tids), len(ltasks)))

    tasks = []
    for s in links:
        for j in range(NCHUNK):
            k = kbase + (s - 1) * NCHUNK + j
            b0 = a_.base + (s - 1) * LINK_BLOCKS + j * CHUNK
            tasks.append((s, k, b0))

    def pkey(s, k):
        return '%s_%s_k%04d' % (a_.grp, a_.part.replace('part_', 'p'), k)

    altmap = plan.get('__alt__', {})
    fresh = [t for t in tasks
             if pkey(t[0], t[1]) not in plan
             and pkey(t[0], t[1]) not in altmap]
    if a_.limit:
        fresh = fresh[:a_.limit]
    tasks = fresh
    log('%s %s：link %d 个 -> 待建 chunk %d 个 (kbase=%d, inflight=%d)'
        % (a_.grp, a_.part, len(links), len(tasks), kbase, a_.inflight))

    t_start = time.time()

    def save():
        tmp = plan_path + '.tmp'
        json.dump(plan, open(tmp, 'w', encoding='utf-8'), indent=1)
        os.replace(tmp, plan_path)

    def resolve_existing(k, b0, wait=0):
        """已存在的节点：必须**块区间也对得上**才算数（探测时建错区间的垃圾节点要跳过）。

        平台的检索索引会滞后几分钟，所以 publish 刚完成时按名字查不到；
        wait>0 时耐心等一会儿再查。"""
        t_end = time.time() + wait
        while True:
            tid = find_existing(a_.grp, a_.part, k) or find_existing_short(a_.grp, a_.part, k)
            if tid:
                lo, hi = bounds_of(tid)
                if lo == b0 and hi == b0 + CHUNK:
                    return tid
                log('  k%04d 已存在但区间是 (%s,%s)，期望 (%d,%d) -> 跳过'
                    % (k, lo, hi, b0, b0 + CHUNK))
                return None
            if time.time() >= t_end:
                return None
            time.sleep(4)

    def one(task):
        s, k, b0 = task
        k0 = k
        j = (k - kbase) % NCHUNK
        key = pkey(s, k)
        tname = 'k%04d' % k
        name = prefix + '_' + tname
        full_short = name.split('.', 1)[1]
        t0 = time.time()
        tid = EXIST.get(k) or resolve_existing(k, b0)
        st = 'exists' if tid else None
        if not tid:
            tid = submit_one(name, full_short, b0, b0 + CHUNK,
                             'Segmented sieve witnesses, blocks %d-%d (%s %s chunk %d, link s%02d)'
                             % (b0, b0 + CHUNK - 1, a_.grp, a_.part, k, s))
            st = 'new' if tid and tid != 'ALREADY' else 'dup'
        alt_key = None
        if tid == 'ALREADY':
            # 平台报 already exists，但节点可能根本不存在（zone 计划预留的**幽灵名**）。
            # 先快速回查（索引滞后），查不到就换备用 k 段另建一个同区间节点。
            tid = resolve_existing(k, b0, wait=5)
            st = 'dup-fixed' if tid else 'dup-bad'
            if not tid:
                # 多级备用 k 段：真幽灵名（zone 计划预留但迟迟不发布）时另建同区间节点
                for alt_base in (a_.alt_kbase, a_.alt_kbase + 10000,
                                 a_.alt_kbase + 20000, a_.alt_kbase + 30000):
                    alt_k = alt_base + (s - 1) * NCHUNK + j
                    alt_name = prefix + '_k%04d' % alt_k
                    alt_short = alt_name.split('.', 1)[1]
                    atid = submit_one(alt_name, alt_short, b0, b0 + CHUNK,
                                      'Segmented sieve witnesses, blocks %d-%d (%s %s chunk %d, link s%02d)'
                                      % (b0, b0 + CHUNK - 1, a_.grp, a_.part, alt_k, s))
                    if atid and atid != 'ALREADY':
                        tid = atid
                        alt_key = pkey(s, alt_k)
                        key = alt_key
                        st = 'alt'
                        break
                if not tid:
                    # 备用段也撞名 -> 再等一会儿回查原名（索引可能刚好追上）
                    tid = resolve_existing(k0, b0, wait=90)
                    st = 'dup-fixed' if tid else 'dup-bad'
        dt = time.time() - t0
        with _lock:
            done[0] += 1
            if tid:
                plan[key] = {'tid': tid, 'b0': b0, 'link': 's%02d' % s,
                             'grp': a_.grp, 'part': a_.part}
                if alt_key:
                    # 记下原名->备用名的映射，重跑时原名不再当成「待建」
                    plan.setdefault('__alt__', {})[pkey(s, k0)] = alt_key
                lt = link_tids.get('s%02d' % s)
                if lt:
                    plan.setdefault('__links__', {})['s%02d' % s] = lt
            else:
                failed.append((key, st))
            save()
            if done[0] % 10 == 0 or st not in ('exists', 'new', 'dup-fixed'):
                log('  [%s] %s (%.0fs) %d/%d' % (key, st, dt, done[0], len(tasks)))
        return key

    with ThreadPoolExecutor(max_workers=a_.inflight) as ex:
        futs = [ex.submit(one, t) for t in tasks]
        for f in as_completed(futs):
            try:
                f.result()
            except Exception as e:
                log('  task EXC %r' % (e,))
    save()
    el = time.time() - t_start
    log('完成：plan %d 条，失败 %d，耗时 %.0fs (%.1f 个/分钟) -> %s'
        % (len(plan), len(failed), el, done[0] / max(1e-9, el) * 60, plan_path))
    if failed:
        log('失败样例: %s' % failed[:10])


if __name__ == '__main__':
    main()
