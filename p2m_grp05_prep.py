#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp05 战区备料（part_3, base 52160000）。

grp04 收官后接着冲 grp05：父节点
  Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp05
  (bb403646-228d-5a3c-9c0c-6a37a77cc3c4) 已存在，区间 b ∈ [52160000, 52200000)
  （= 块 52160000-52199999，40,000 块），但分解树是空的 —— 全新战区。

本脚本：
  1) 只**继承平台已有的 link 节点**（不新建；新建走并发的 p2m_bootstrap_links_conc.py）
  2) 建 chunk 节点（k0001..k2000，每个 20 块，批量 25/请求）
  3) 平台名字被预留时自动改用 b 变体（grp04 全层 plain 名都被预留）
  4) 回收每个节点的 theorem_id，写出
     all_grp05_ids.json / chunk_plan_grp05.json / grp05_all_links.json /
     grp05_open_links.json / parent_tids_grp05.json（CI 直接用）

用法：
  python p2m_grp05_prep.py --dry-run        # 只看现状
  python p2m_grp05_prep.py --stage chunks   # 只建 chunk
  python p2m_grp05_prep.py                  # 默认（link 只回收已有的 + chunk）
"""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
from p2m_ci_api import g, post

# 参数化：GRP / BASE / PARENT_TID 可用环境变量覆盖（grp05 为默认值），
# 这样同一份脚本可服务 grp07/grp08 等后续战区。
GRP = os.environ.get('P2M_GRP', 'grp05')
PART = os.environ.get('P2M_PART', 'part_3')
BASE = int(os.environ.get('P2M_GRPBASE', '52160000'))
GRPBASE = BASE          # natural_language() 沿用 grp04 的函数体，用这个名字
PARENT_TID = os.environ.get('P2M_PARENT_TID', 'bb403646-228d-5a3c-9c0c-6a37a77cc3c4')
PARENT_NAME = ZSEG.parent_full(PART, GRP)
PREFIX = ZSEG.prefix_full(PART, GRP)
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ['computational-number-theory', 'goldbach', 'richstein', 'sieve']
# 层级参数：兼容模式 —— 优先用 p8_struct_<grp>.json（bootstrap 探测后写入），
# 其次环境变量，最后平台探测（别人用别的切分建过这个 grp 时沿用他的）。
# 2026-12-23 grp05 事故：平台上已有 80 link × 500 块的同名 link，
# 我们硬编码 20/100/2000 会复用错节点 -> 区间断裂 -> 40 核空转。
import p2m_p8_struct as _pstruct
_STRUCT = _pstruct.resolve(GRP, BASE, part=PART,
                            chunk=int(os.environ.get('P2M_CHUNK', '20')),
                            env={k: v for k, v in os.environ.items()
                                 if k in ('P2M_NLINK', 'P2M_NCHUNK', 'P2M_LINK_BLOCKS')})
LINK_BLOCKS = int(_STRUCT['link_blocks'])
CHUNK = int(_STRUCT['chunk'])
NLINK = int(_STRUCT['nlink'])
NCHUNK = int(_STRUCT['nchunk'])
print('[prep] %s/%s 结构: %d link × %d chunk × %d 块（来源 %s）'
      % (PART, GRP, NLINK, NCHUNK, LINK_BLOCKS, _STRUCT.get('source')), flush=True)
TOTAL_CHUNK = NLINK * NCHUNK
BATCH = int(os.environ.get('P2M_BATCH', '25'))
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '4'))
RETRY_BACKOFF = float(os.environ.get('P2M_RETRY_BACKOFF', '20'))

# registry 文件名后缀：不同 part 的同名 grp（如 part_3 grp17 与 part_4 grp17）
# 用 P2M_TAG 隔离，避免互相覆盖；默认空串，老战区文件名不变。
TAG = os.environ.get('P2M_TAG', '')
_suf = ('_' + TAG) if TAG else ''
IDS = os.path.join(WD, 'all_%s_ids%s.json' % (GRP, _suf))
PLAN = os.path.join(WD, 'chunk_plan_%s%s.json' % (GRP, _suf))
LINKS = os.path.join(WD, '%s_all_links%s.json' % (GRP, _suf))
OPEN_LINKS = os.path.join(WD, '%s_open_links%s.json' % (GRP, _suf))
PARENTS = os.path.join(WD, 'parent_tids_%s%s.json' % (GRP, _suf))
SOURCE_TMPL = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
               '1745-1749, https://doi.org/10.1096/S0025-5718-00-01290-4, Section 2 (the segmented '
               'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
               'contiguous block-range subgoal of the parent '
               '`%s')
SOURCE = SOURCE_TMPL % PARENT_NAME


def log(*a):
    print('[prep %s %s]' % (GRP, time.strftime('%H:%M:%S')), *a, flush=True)


def link_name(s, suffix=''):
    return PREFIX + 's%02d' % s + suffix


def chunk_name(k, suffix=''):
    return PREFIX + 'k%04d' % k + suffix


def link_b0(s):
    return BASE + (s - 1) * LINK_BLOCKS


def chunk_b0(k):
    return BASE + (k - 1) * CHUNK


def short(name):
    return name.split('.')[-1]


def theorem_body(shortname, lo, hi):
    return ("""namespace Richstein2001
theorem %s (b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q := by sorry
end Richstein2001""" % (shortname, lo, hi))


def natural_language(lo, hi, role, parent_ref):
    return ("For every block index $b$ with\n\n$$\n%d\\le b<%d,\n$$\n\n"
            "every even integer $n$ with $\\max(4,10^6 b)\\le n\\le "
            "\\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, "
            "$2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to "
            "$2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)$] "
            "(\\x60GoldbachSieve.survivors\\x60).\n\n"
            "Role: %s of \\x60%s\\x60 "
            "(blocks %d-%d); the block indices %d-%d are proved together in "
            "one file, as self-contained coverage walks, one per block, each cut at the "
            "block boundary.\n\n"
            "Key steps: every prime \\x60q\\x60 used by the walk is certified by Pocklington's "
            "criterion, packaged as a Pocklington record $(a, R, f_i^{e_i})$ with the order "
            "condition $a^{F/f}\\not\\equiv 1 \\pmod q$; the frame \\x60RSFrame\\x60 re-derives "
            "primality of \\x60q\\x60 from the record alone, so no external primality table is "
            "trusted. The walk maintains an invariant: every even integer below the current "
            "position is already a sum $p + q$ with $p$ a prime $\\le 5569$, and the bitmask $M$"
            "records which of the next even positions are covered. A step of length $d$ moves the "
            "position to $q + 3$ with $q = \\mathrm{pos} + d - 3$, requires the even positions in "
            "the step to be covered already, and then adds the translate $q + p$ for every prime "
            "$p \\le 5569$, i.e. the fixed mask \\x60SPM3\\x60."
            % (lo, hi, role, parent_ref, GRPBASE, GRPBASE + NLINK * LINK_BLOCKS - 1, lo, hi - 1))


# source 里必须写 "the parent `X`" —— 平台靠这个措辞把节点自动挂到父节点的分解树上。
# （grp16 的 s43 从未提交过证明却已出现在父树的 80 个 children 里，说明挂树发生在
#   发布时，依据 source 的父引用，而不是靠提交证明。）
SOURCE_TMPL = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
               '1745-1749, https://doi.org/10.1096/S0025-5718-00-01290-4, Section 2 (the segmented '
               'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
               'contiguous block-range subgoal of the parent '
               '`%s`')
SOURCE = SOURCE_TMPL % PARENT_NAME


def link_prob(s, suffix=''):
    nm = link_name(s, suffix)
    lo = link_b0(s)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s link %d%s of %d)'
                         % (lo, lo + LINK_BLOCKS - 1, GRP, s, suffix, NLINK),
        'formal_statement': theorem_body(short(nm), lo, lo + LINK_BLOCKS),
        'natural_language_statement': natural_language(
            lo, lo + LINK_BLOCKS,
            'one of the %d contiguous %d-block links' % (NLINK, LINK_BLOCKS), PARENT_NAME),
        'preamble': PREAMBLE,
        'source': SOURCE,
        'tags': TAGS,
    }


def chunk_prob(k, suffix=''):
    nm = chunk_name(k, suffix)
    lo = chunk_b0(k)
    link = 's%02d' % ((k - 1) // NCHUNK + 1)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d%s of %d)'
                         % (lo, lo + CHUNK - 1, GRP, k, suffix, TOTAL_CHUNK),
        'formal_statement': theorem_body(short(nm), lo, lo + CHUNK),
        'natural_language_statement': natural_language(
            lo, lo + CHUNK,
            'one of the %d contiguous %d-block chunks of link %s' % (NCHUNK, CHUNK, link),
            PREFIX + link),
        'preamble': PREAMBLE,
        'source': SOURCE,
        'tags': TAGS,
    }


def err_names(errors):
    out = []
    for e in errors or []:
        m = re.search(r'theorem_name \*"([^"]+)\*"', str(e))
        if not m:
            m = re.search(r'theorem_name "([^"]+)"', str(e))
        if m:
            out.append(m.group(1))
    return out


def submit(problems, tag):
    try:
        r = post('/submit-problem', {'problems': problems})
    except Exception as e:
        log('%s submit FAILED %r' % (tag, e))
        time.sleep(BATCH_PAUSE)
        return [], []
    jobs = r.get('jobs') or []
    errs = r.get('errors') or []
    log('%s -> %d queued, %d errors' % (tag, len(jobs), len(errs)))
    if errs:
        log('    err: %s' % str(errs[0])[:160])
    return jobs, err_names(errs)


def find_tid(name):
    """按名字查 theorem_id。

    平台检索对长串分词会失效（只按最后 1-2 段查），所以用短后缀查、再按全名比对。
    """
    suffix = '_'.join(name.split('_')[-2:]) if name.count('_') > 1 else name.split('_')[-1]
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


def existing_chunk_nodes():
    """扫描平台上本 grp 已存在的 chunk 节点 -> {(lo, hi): [(name, tid, status), ...]}。

    「已经有的节点不用建」：区间对得上的直接复用，不再另建一份 b 变体。
    背景：平台在发布父节点时会物化整棵 chunk 树（本 grp 曾一次出现 2000 个
    k0001..k2000），同一个 grp 重建（换结构/换批次）时这些区间已经有节点，
    再建一份 b 变体就是纯重复：part_6 grp25 的 k0788 与 k0788b 就是同区间两份。

    来源（都不依赖搜索索引，搜索索引分词太散，扫不全）：
      1) 父节点分解树里的 link 节点 -> 它们各自的 children（chunk 节点，title 里带区间）；
      2) block_index_<grp><tag>.json（sweep 维护的区块索引：每个区间的候选节点）。
    """
    out = {}

    def add(name, tid, status, title):
        if not name or not tid or not name.startswith(PREFIX):
            return
        m = re.search(r'blocks (\d+)-(\d+)', title or '')
        if not m:
            return
        out.setdefault((int(m.group(1)), int(m.group(2))), []).append((name, tid, status))

    # 1) 父树 -> link -> children
    try:
        d = g('/theorems/%s/decompositions' % PARENT_TID)
        links = []
        for dec in (d.get('decompositions') or []):
            if dec.get('deprecated_at'):
                continue
            for c in (dec.get('children') or []):
                nm, tid = c.get('theorem_name'), c.get('theorem_id')
                if nm and tid and nm.startswith(PREFIX) and re.match(r'^s\d+[a-z]*$', nm[len(PREFIX):]):
                    links.append((nm, tid))

        def kids(it):
            nm, tid = it
            try:
                dd = g('/theorems/%s/decompositions' % tid)
            except Exception:
                return []
            return [(c.get('theorem_name'), c.get('theorem_id'), c.get('status'),
                     c.get('theorem_title') or '')
                    for dec in (dd.get('decompositions') or [])
                    for c in (dec.get('children') or []) if c.get('theorem_name')]

        with ThreadPoolExecutor(max_workers=12) as ex:
            for lst in ex.map(kids, links):
                for nm, tid, st, ttl in lst:
                    add(nm, tid, st, ttl)
    except Exception as e:
        log('existing chunk scan (tree) failed: %r' % (repr(e)[:100],))

    # 2) 区块索引文件（sweep 维护）
    try:
        bp = os.path.join(WD, 'block_index_%s%s.json' % (GRP, _suf))
        if os.path.exists(bp):
            idx = json.load(open(bp, encoding='utf-8'))
            for b0, arr in idx.items():
                for e in arr:
                    add(e.get('name'), e.get('tid'), e.get('status'),
                        e.get('theorem_title') or ('blocks %s-%s' % (b0, e.get('hi'))))
    except Exception as e:
        log('existing chunk scan (block index) failed: %r' % (repr(e)[:100],))

    log('平台已有 chunk 节点区间 %d 种' % len(out))
    return out


def find_range_node(k):
    """按**区间标题**检索平台，找同区间已存在的 chunk 节点（返回全名或 None）。

    为什么需要它（2026-12-24 实测 part_9 grp20）：
      别人（或更早的会话）在同一 grp 建的 chunk 节点既不在我们的父树分解里，
      本地区块索引也可能还没刷新到 —— existing_chunk_nodes() 看不到它们。
      于是我们的 bootstrap 认为「这个区间没有节点」→ 建 plain；而 plain 名已被
      占（对方用的是同一个名字）→ 退回建 b 变体 → 同一区间两份节点，
      接着还会把已经证过的区间再证一遍（纯浪费核验额度）。
    """
    try:
        import p2m_block_search as BS
        b0 = chunk_b0(k)
        nodes = BS.search_block(b0, CHUNK)
    except Exception as e:
        log('k%d 区间检索失败（忽略）: %r' % (k, repr(e)[:80]))
        return None
    if not nodes:
        return None
    ns = PREFIX.split('.', 1)
    full_ns = ns[0] if len(ns) > 1 else ''
    short_pfx = ns[-1]
    for tid, name, st, lo, hi in nodes:
        nm = name if name.startswith(PREFIX) else ((full_ns + '.' + name) if full_ns else name)
        if not nm.startswith(PREFIX):
            continue
        if not nm.split('.', 1)[-1].startswith(short_pfx):
            continue
        return nm
    return None


def collect_tids(names, workers=12):
    out = {}
    def q(n):
        return n, find_tid(n)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for n, tid in ex.map(q, names):
            if tid:
                out[n] = tid
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--stage', default='all', choices=['all', 'links', 'chunks'])
    ap.add_argument('--start', type=int, default=1, help='从第几个 chunk 开始建')
    a = ap.parse_args()

    links = {}
    try:
        links.update(json.load(open(LINKS, encoding='utf-8')))
    except Exception:
        pass
    ids = {}
    try:
        ids.update(json.load(open(IDS, encoding='utf-8')))
    except Exception:
        pass

    # ---- link：只回收平台已有 link，绝不新建（新建走 p2m_bootstrap_links_conc.py 并发）
    if a.stage in ('all', 'links'):
        missing = []
        adopted = 0
        for s in range(1, NLINK + 1):
            if links.get('s%02d' % s) or links.get('s%02db' % s):
                continue
            tid = find_tid(link_name(s))
            if tid:
                links['s%02d' % s] = tid
                adopted += 1
                continue
            tid = find_tid(link_name(s, 'b'))
            if tid:
                links['s%02db' % s] = tid
                adopted += 1
                continue
            missing.append(s)
        log('link：平台回收 %d 个，缺失 %d 个%s'
            % (adopted, len(missing),
               (' -> %s' % ['s%02d' % s for s in missing]) if missing else ''))
        if missing:
            log('不新建 link；请用并发脚本：P2M_API_KEY=... python p2m_bootstrap_links_conc.py')
            if not a.dry_run:
                raise SystemExit('links missing on platform (no new links created here)')
        else:
            json.dump({k: v for k, v in links.items() if v},
                      open(LINKS, 'w', encoding='utf-8'), indent=1, sort_keys=True)

    # ---- chunk
    if a.stage in ('all', 'chunks'):
        # 外部已 Proved link 段已完整覆盖的 chunk 区间：不再建节点（我们 link 的 sketch
        # 会直接 import + exact 外部定理，这些 chunk 永远用不到）。未覆盖区间照常建。
        try:
            import p2m_ext_links as EXT
            ext_segs = EXT.external_proved_segments(
                g, GRP, PART, BASE, NLINK, LINK_BLOCKS, CHUNK,
                parent_tid=PARENT_TID, refresh=True)
        except Exception as e:
            log('ext segments scan failed: %r' % (repr(e)[:100],))
            ext_segs = []
        made = []
        n_cov_skip = 0
        n_reuse = 0
        reused = {}          # chunk 号 -> 复用的节点全名（名字不是 k%04d / k%04db 时）
        exist = existing_chunk_nodes()
        # 「已在用」的节点：ids 登记 + 上轮 plan。重跑 bootstrap 时必须沿用同一批节点，
        # 否则 dispatch 证的是 A、link 的 sketch import 的是 B，link 永远收不了口。
        known_tids = set(v for v in (ids or {}).values() if v)
        slot_tid = {}
        try:
            if os.path.exists(PLAN):
                _old = json.load(open(PLAN, encoding='utf-8'))
                for _k, _m in _old.items():
                    if isinstance(_m, dict) and _m.get('tid'):
                        known_tids.add(_m['tid'])
                        try:
                            slot_tid[int(_k.split('_k')[-1].rstrip('b'))] = _m['tid']
                        except Exception:
                            pass
        except Exception as e:
            log('旧 plan 读取失败（忽略）: %r' % (repr(e)[:80],))
        processed = set()
        for s in range(1, NLINK + 1):
            first = 1 + (s - 1) * NCHUNK
            ks_all = [k for k in range(first, first + NCHUNK) if k >= a.start]
            part = [k for k in ks_all
                    if not (ext_segs and EXT.covered_by_external(BASE + (k - 1) * CHUNK, CHUNK, ext_segs))]
            n_cov_skip += len(ks_all) - len(part)
            processed.update(part)
            for i in range(0, len(part), BATCH):
                ks = part[i:i + BATCH]
                # 「已经有的节点不用建」：区间上已有节点就直接复用（只登记，不新建）。
                # 平台发布父节点时会物化整棵 chunk 树；同 grp 重建时这些区间已经有节点，
                # 再建一份 b 变体就是同区间两份节点（part_6 grp25 k0788 / k0788b）。
                need = []
                n_hit = 0
                for k in ks:
                    lo = chunk_b0(k)
                    cands = exist.get((lo, lo + CHUNK - 1)) or []
                    if not cands:
                        need.append(k)
                        continue
                    plain = chunk_name(k)
                    # 优先沿用**本槽位当前在用**的节点（重跑 bootstrap 不能换树：dispatch 证的是 A、
                    # link 的 sketch import 的是 B，link 就永远收不了口），其次 ids 登记过的、
                    # 再次已 Proved（省掉证明），最后 plain 本名。
                    pick = sorted(cands, key=lambda c: (0 if c[1] == slot_tid.get(k) else 1,
                                                        0 if c[1] in known_tids else 1,
                                                        0 if c[2] == 'Proved' else 1,
                                                        0 if c[0] == plain else 1))[0]
                    nm = pick[0]
                    made.append(nm)
                    if nm not in (plain, chunk_name(k, 'b')):
                        reused[k] = nm
                    n_hit += 1
                n_reuse += n_hit
                if n_hit:
                    log('复用已存在的 chunk 节点 %d/%d（不新建）' % (n_hit, len(ks)))
                if not need or a.dry_run:
                    continue
                probs = [chunk_prob(k) for k in need]
                jobs, names = submit(probs, 'chunks k%d..k%d' % (need[0], need[-1]))
                for j in jobs:
                    nm = j.get('name') or j.get('theorem_name')
                    for k in need:
                        if nm == chunk_name(k):
                            made.append(chunk_name(k))
                retry = [k for k in need if chunk_name(k) in names]
                if retry:
                    # plain 名被占 —— 先按区间检索平台：很可能**同一区间**已经有人
                    # 建好节点（对方或更早会话建的）。检到就复用，绝不再建 b 副本
                    # （part_9 grp20 实测：07:24 因为看不到对方 05:03 建好的 plain
                    #  k1975，又建了 b1975 并重复证了一遍）。
                    rest = []
                    for k in retry:
                        nm = find_range_node(k)
                        if nm:
                            made.append(nm)
                            reused[k] = nm
                            log('k%d：plain 名被占，但同区间已有节点 %s -> 复用（不建 b 副本）'
                                % (k, nm.split('.')[-1]))
                        else:
                            rest.append(k)
                    retry = rest
                if retry:
                    # plain 名被占，但区间上没有可用节点（别人用同名建了别的区间）——
                    # 换后缀名重建，区间不重叠。
                    probs2 = [chunk_prob(k, 'b') for k in retry]
                    jobs2, names2 = submit(probs2, 'chunks(b) k%d..k%d' % (retry[0], retry[-1]))
                    for j in jobs2:
                        nm = j.get('name') or j.get('theorem_name')
                        for k in retry:
                            if nm == chunk_name(k, 'b'):
                                made.append(chunk_name(k, 'b'))
                    # 已经存在（报 already exists）也算登记，保证重跑幂等
                    for k in retry:
                        if chunk_name(k, 'b') in names2:
                            made.append(chunk_name(k, 'b'))
                time.sleep(BATCH_PAUSE)
            if s % 10 == 0:
                log('link s%02d 的 chunk 提交完毕（累计 %d，跳过外部已证覆盖 %d）' % (s, len(made), n_cov_skip))

    # ---- 回收 tid + 落盘
    # --stage links 时 chunk 阶段没跑，made 未定义；收尾无条件引用会 UnboundLocalError。
    made = locals().get('made', [])
    reused = locals().get('reused', {})
    processed = locals().get('processed', set())
    # 吸收的 label 可能对应 s05b 等后缀节点：用 bootstrap 写的 name map 找回真实全名
    nm_path = os.path.join(WD, '%s_link_names%s.json' % (GRP, _suf))
    name_map = json.load(open(nm_path, encoding='utf-8')) if os.path.exists(nm_path) else {}

    def _lab_full(lab):
        if lab in name_map and name_map[lab]:
            return name_map[lab]
        m = re.match(r'^s(\d+)([a-z]*)$', lab)
        return link_name(int(m.group(1)), m.group(2)) if m else link_name(lab)

    link_names = [_lab_full(lab) for lab in links.keys()]
    chunk_ids = {}
    # 先按名字找回 chunk 的后缀（plain 还是 b）；复用到自定义名字的也要登记
    for k in range(1, TOTAL_CHUNK + 1):
        if k in reused:
            # 复用来的节点可能带 b 后缀（甚至别人的命名）：按**它自己的名字**登记，
            # 免得 plan 里 key 与节点名对不上（dispatch 靠 key 算 b0）。
            _nm = reused[k]
            _m2 = re.search(r'_k(\d+)(b?)$', _nm.split('.')[-1])
            if _m2:
                chunk_ids['%04d%s' % (int(_m2.group(1)), _m2.group(2))] = _nm
            else:
                chunk_ids['%04d' % k] = _nm
            continue
        for suf in ('', 'b'):
            nm = chunk_name(k, suf)
            key = '%04d%s' % (k, suf)
            if key in ids or nm in made:
                chunk_ids[key] = nm
                break
    log('待回收 tid：link %d + chunk %d' % (len(link_names), len(chunk_ids)))
    tids = collect_tids(link_names + list(chunk_ids.values()))
    log('回收 %d 个 tid' % len(tids))

    for lab in list(links):
        m = re.match(r'^s(\d+)([a-z]*)$', lab)
        if not m:
            continue
        nm = _lab_full(lab)
        if nm in tids:
            links[lab] = tids[nm]
    json.dump(links, open(LINKS, 'w', encoding='utf-8'), indent=1, sort_keys=True)

    ids_out = {}
    unresolved = []
    for key, nm in chunk_ids.items():
        if nm in tids:
            ids_out[key] = tids[nm]
        else:
            unresolved.append((key, nm))
    # 2026-12-27 grp14 事故：k1665 的 publish job **静默失败**（那批提交报
    # "25 queued, 0 errors"，平台侧最终没落地），名字搜不到 tid ->
    # 这一条被静默丢掉：ids 1999 条、plan 1999 条；
    # 而 s07 的 250 个 chunk 正好少一个 -> sweep 凑不齐件数 ->
    # s07 的 sketch 永远投不出去 -> s07 永远 Open。
    # 现在：解析不到的先按**旧登记**兜底，再按**区间**找节点；
    # 仍然找不到的明确报警 + 落盘，不再无声消失。
    recovered = 0
    for key, nm in list(unresolved):
        old = (ids or {}).get(key)
        if old:
            ids_out[key] = old
            recovered += 1
            unresolved.remove((key, nm))
            continue
        try:
            k = int(key.rstrip('b'))
        except Exception:
            continue
        nm2 = find_range_node(k)
        if nm2:
            t2 = find_tid(nm2)
            if t2:
                ids_out[key] = t2
                recovered += 1
                unresolved.remove((key, nm))
    if recovered:
        log('兜底找回 %d 个 chunk 的 tid（旧登记或按区间检索）' % recovered)
    if unresolved:
        log('!! 有 %d 个 chunk 没能解析出 tid（平台侧可能没建成功）：%s'
            % (len(unresolved), ', '.join(k for k, _ in unresolved[:40])))
    # 完整性核对：本轮处理过的 chunk（已排除外部已证覆盖）必须都有登记。
    missing = sorted(k for k in processed
                     if ('%04d' % k) not in ids_out and ('%04db' % k) not in ids_out)
    if missing:
        log('!! 完整性核对：处理了 %d 个 chunk，ids 只有 %d 条，缺 %d 个：%s'
            % (len(processed), len(ids_out), len(missing),
               ', '.join('k%04d' % k for k in missing[:40])))
    try:
        json.dump({'missing': ['k%04d' % k for k in missing],
                   'unresolved': [k for k, _ in unresolved]},
                  open(os.path.join(WD, 'missing_chunks%s.json' % _suf), 'w',
                       encoding='utf-8'), indent=1)
    except Exception as e:
        log('missing_chunks 写盘失败 %r' % (repr(e)[:80],))
    json.dump(ids_out, open(IDS, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    log('ids: %d，links: %d' % (len(ids_out), len([v for v in links.values() if v])))

    plan = {}
    for key, tid in ids_out.items():
        n = int(key.rstrip('b'))
        nm = chunk_ids.get(key) or chunk_name(n, 'b' if key.endswith('b') else '')
        plan['%s_k%s' % (GRP, key)] = {'tid': tid, 'b0': chunk_b0(n),
                                       'link': 's%02d' % ((n - 1) // NCHUNK + 1),
                                       'name': nm}
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    log('plan: %d 条' % len(plan))

    # 未证 link（CI 的 sketch 阶段要用）
    openl = {}
    for lab, tid in sorted(links.items()):
        if not tid:
            continue
        try:
            st = g('/theorems/%s' % tid).get('status')
        except Exception:
            st = None
        if st != 'Proved':
            openl[lab] = tid
    json.dump(openl, open(OPEN_LINKS, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    log('未证 link: %d' % len(openl))

    json.dump({GRP: PARENT_TID}, open(PARENTS, 'w', encoding='utf-8'), indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
