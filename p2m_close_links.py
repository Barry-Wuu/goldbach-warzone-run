#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""link 归约收口：某个 grp/part 下，凡是 25 个 chunk 全部 Proved 的 link，
就把它证掉（import 25 个 chunk 定理 + by_cases 把 b 分派到唯一那个 chunk）。

chunk 来源有两条路：
  1) link 的**分解树**（link 交过证明时平台建起来的）—— 最权威；
  2) **plan**（chunk_plan_*.json 里带 link 标签）—— 兜底，给「从没交过证明、
     分解树是空」的 link 用（新建的 chunk 节点还没挂进任何树）。

用法:
    python p2m_close_links.py --plan chunk_plan_grp12.json --grp grp12 --part part_4 \
        [--submit] [--only s48,s49]
"""
import argparse, json, os, re, sys, time, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
from p2m_ci_api import g, token

BASE = 'https://prove2.me/api/v1'
P = 'Richstein2001'


def log(*a):
    print('[close %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def scan_links(grp, part):
    """扫出该 part 的全部 link 节点，key 用**标签**（'s72' / 's72b'）。

    标签可能带字母后缀：官方名被 zone 计划预留成幽灵时，会另建 '<s>b' 变体
    （仓库先例 grp11_s01b / s03b / s04b），纯数字正则会漏掉它们。
    """
    pat = re.compile(re.escape(ZSEG.seg_for_part(part)) + '_' + part + '_' + grp + r'_s(\d+)([a-z]?)$')
    out = {}
    off = 0
    while off < 20000:
        r = g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (grp, off))
        ts = r.get('theorems') or []
        for t in ts:
            m = pat.search(t.get('theorem_name') or '')
            if m:
                lab = 's' + m.group(1) + (m.group(2) or '')
                out[lab] = (t.get('theorem_id'), t.get('status'),
                            t.get('theorem_name'))
        if len(ts) < 200:
            break
        off += 200
    return out


def bounds_of(tid):
    st = g('/theorems/' + tid).get('formal_statement') or ''
    m = re.search(r'hlo : (\d+) <= b', st)
    m2 = re.search(r'hhi : b < (\d+)', st)
    return (int(m.group(1)) if m else None, int(m2.group(1)) if m2 else None)


def tree(tid):
    r = g('/theorems/%s/decompositions' % tid)
    best = []
    for dec in (r.get('decompositions') or []):
        ch = [c for c in dec.get('children', []) if c.get('theorem_id')]
        if len(ch) > len(best):
            best = ch
    return best


def build_sketch(link_tid, items):
    """items: [(b0, b1, 定理名, tid)] 按块区间排序。"""
    lo, hi = bounds_of(link_tid)
    L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for _, _, nm, _ in items:
        L.append('import Theorems.Thm_' + nm.replace('.', '_'))
    L += ['', 'set_option maxRecDepth 200000',
          'theorem solution (b : Nat) (hb : b < 400000001)',
          '    (hlo : %d <= b) (hhi : b < %d) :' % (lo, hi),
          '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))',
          '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->',
          '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /' + chr(92),
          '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)',
          '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /' + chr(92),
          '          n = p + q := by']
    n = len(items)
    for i, (b0, b1, nm, _tid) in enumerate(items):
        call = 'exact %s b hb (by omega) ' % nm
        if i < n - 1:
            L.append('  by_cases hk%d : b < %d' % (i, b1))
            L.append('  ' + call + 'hk%d' % i)
        else:
            L.append('  ' + call + '(by omega)')
    return chr(10).join(L) + chr(10), lo, hi


def submit(tid, path, expl):
    bnd = '----wb' + uuid.uuid4().hex
    body = []
    for k, v in (('theorem_id', tid), ('proof_type', 'prove'), ('explanation', expl)):
        body.append(('--%s' % bnd + chr(13) + chr(10) +
                     'Content-Disposition: form-data; name="%s"' % k + chr(13) + chr(10) +
                     chr(13) + chr(10) + v + chr(13) + chr(10)).encode())
    body.append(('--%s' % bnd + chr(13) + chr(10) +
                 'Content-Disposition: form-data; name="file"; filename="solution.lean"' +
                 chr(13) + chr(10) + 'Content-Type: text/plain' + chr(13) + chr(10) +
                 chr(13) + chr(10)).encode())
    body.append(open(path, 'rb').read())
    body.append((chr(13) + chr(10) + '--%s--' % bnd + chr(13) + chr(10)).encode())
    req = urllib.request.Request(
        BASE + '/verify', data=b''.join(body), method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
                 'Content-Type': 'multipart/form-data; boundary=' + bnd})
    return json.loads(urllib.request.urlopen(req, timeout=180).read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', default='')
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--submit', action='store_true')
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    plan = {}
    if a.plan:
        pp = os.path.join(WD, a.plan)
        if os.path.exists(pp):
            plan = json.load(open(pp, encoding='utf-8'))
    links = scan_links(a.grp, a.part)
    log('%s %s：link %d 个' % (a.grp, a.part, len(links)))
    bylink = {}
    for key, v in plan.items():
        if v.get('grp') != a.grp or v.get('part') != a.part:
            continue
        bylink.setdefault(v['link'], []).append((key, v))
    only = set(x.strip() for x in a.only.split(',') if x.strip())
    stat = {'proved': 0, 'ready': 0, 'wait': 0, 'nochunks': 0}
    def _skey(lab):
        # 排序用数字部分，标签变体（s72b）排在 s72 后面
        m = re.match(r's(\d+)([a-z]?)$', lab)
        return (int(m.group(1)) if m else 0, m.group(2) if m else '')

    def _snum(lab):
        # 变体标签（s72b）取数字部分；int(lab[1:]) 会在 '72b' 上抛 ValueError
        m = re.match(r's(\d+)', lab)
        return int(m.group(1)) if m else 0
    todo = [s for s in sorted(links, key=_skey) if links[s][1] != 'Proved'
             and (not only or s in only or ('s%02d' % _snum(s)) in only)]
    with ThreadPoolExecutor(max_workers=12) as ex:
        trees = dict(zip(todo, ex.map(lambda s: tree(links[s][0]), todo)))
    for s in todo:
        tid, st, name = links[s]
        ch = trees[s]
        src_items = None
        if ch:
            with ThreadPoolExecutor(max_workers=12) as ex:
                sts = list(ex.map(lambda c: g('/theorems/' + c['theorem_id']).get('status'), ch))
            if all(x == 'Proved' for x in sts):
                src_items = []
                # 25 个 chunk 的区间界要 25 次 API 调用，串行太慢 -> 并发取
                with ThreadPoolExecutor(max_workers=12) as ex:
                    bs = list(ex.map(lambda c: bounds_of(c['theorem_id']), ch))
                for c, (lo, hi) in zip(ch, bs):
                    src_items.append((lo, hi, c.get('theorem_name'), c['theorem_id']))
        else:
            pc = bylink.get(s, [])
            if pc:
                with ThreadPoolExecutor(max_workers=12) as ex:
                    sts = list(ex.map(lambda kv: g('/theorems/' + kv[1]['tid']).get('status'), pc))
                if all(x == 'Proved' for x in sts):
                    src_items = []
                    with ThreadPoolExecutor(max_workers=12) as ex:
                        bs = list(ex.map(lambda kv: bounds_of(kv[1]['tid']), pc))
                    for (key, v), (lo, hi) in zip(pc, bs):
                        k = int(key.split('_k')[-1])
                        src_items.append((lo, hi,
                                          '%s.%s_k%04d'
                                          % (P, ZSEG.parent_short(a.part, a.grp), k), v['tid']))
        if not src_items:
            stat['wait' if ch or bylink.get(s) else 'nochunks'] += 1
            continue
        src_items.sort(key=lambda x: (x[0] if x[0] is not None else 0))
        src, lo, hi = build_sketch(tid, src_items)
        out = os.path.join(WD, 'p2m_sketch_%s_%s_%s.lean' % (a.grp, a.part, s))
        open(out, 'w', encoding='utf-8').write(src)
        stat['ready'] += 1
        log('%s 就绪（%d chunk，%d bytes）' % (s, len(src_items), len(src.encode('utf-8'))))
        if not a.submit:
            continue
        expl = ('Reduction sketch for %s %s link %s (blocks %d-%d): import the %d chunk '
                'theorems and dispatch b to the unique chunk covering it by nested '
                'by_cases; each chunk is a 20-block direct certificate closed by '
                'RSFrame.block_of_cov.' % (a.grp, a.part, s, lo, hi, len(src_items)))
        try:
            r = submit(tid, out, expl)
            log('  submitted -> %s' % json.dumps(r)[:110])
        except Exception as e:
            log('  submit failed: %r' % (e,))
    log('统计: %s' % stat)


if __name__ == '__main__':
    main()
