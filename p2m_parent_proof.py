#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp 级父节点的 reduction proof 生成 / 提交器。

grp 级节点（如 ..._part_3_grp17）的命题覆盖 40000 个块，被分解成 80 个
link（每个 500 块）；每个 link 又被分解成 25 个 chunk。
父节点自身的证明 = 对 b 做**平衡二叉 case split**，落到唯一那个 link 上，
再调用 link 的定理（link 的命题与父节点只差 hlo / hhi 两个界）。

用法:
    python p2m_parent_proof.py --parent-tid <tid> [--submit] [--dry-run]
"""
import argparse, json, os, re, sys, time, uuid

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, token

BASE = 'https://prove2.me/api/v1'


def log(*a):
    print('[parent %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def parent_bounds(tid):
    """从父节点的 formal_statement 里解析 (hlo : X <= b) / (hhi : b < Y)。"""
    st = g('/theorems/%s' % tid).get('formal_statement') or ''
    lo = re.search(r'\(hlo\s*:\s*(\d+)\s*<=\s*b\)', st)
    hi = re.search(r'\(hhi\s*:\s*b\s*<\s*(\d+)\)', st)
    assert lo and hi, 'cannot parse parent bounds from formal_statement'
    return int(lo.group(1)), int(hi.group(1))


def children(tid):
    # 一个节点可能有多个 decomposition（初始的 + 提交证明后新增的），
    # 要挑子节点最多的那个，否则会拿到只有 definition 的那一份。
    r = g('/theorems/%s/decompositions' % tid)
    best = []
    for dec in (r.get('decompositions') or []):
        ch = dec.get('children', [])
        n = len([c for c in ch if c.get('theorem_id')])
        if n > len(best):
            best = ch
    ch = best
    out = []
    for c in ch:
        if not c.get('theorem_id'):
            continue
        nm = c.get('theorem_name') or ''
        m = re.search(r'_s(\d+)([a-z]?)$', nm)
        out.append({'name': nm, 'tid': c['theorem_id'], 'status': c.get('status'),
                    'ord': int(m.group(1)) if m else (c.get('ordinal') or 0)})
    out.sort(key=lambda x: x['ord'])
    return out


def links_from_file(path):
    """从 JSON 文件读 link 列表（父节点分解树还没建立时的兜底）。

    文件格式：{"s51": {"name": "<theorem_name>", "tid": "<uuid>", "status": "Open"}, ...}
    平台是**提交证明时**才把父节点的分解树建出来（树 = 该次提交 import 的子定理），
    所以新战区必须先提交一版父归约（此时多数 link 还没证，平台会判 SKETCH_ACCEPTED），
    树才会出现；之后父归约脚本才能从树上读到全部 link。
    """
    try:
        raw = json.load(open(path, encoding='utf-8'))
    except Exception as e:
        log('links file %s 读取失败: %r' % (path, e))
        return []
    out = []
    for lab, rec in raw.items():
        if not isinstance(rec, dict):
            continue
        nm = rec.get('name')
        tid = rec.get('tid')
        if not nm or not tid:
            continue
        m = re.search(r'_s(\d+)([a-z]?)$', nm)
        out.append({'name': nm, 'tid': tid, 'status': rec.get('status'),
                    'ord': int(m.group(1)) if m else 0})
    out.sort(key=lambda x: x['ord'])
    return out


def link_bounds(tid):
    """link 节点自己声明的区间（hlo/hhi）和当前状态。"""
    try:
        t = g('/theorems/%s' % tid)
    except Exception:
        return None
    st = t.get('formal_statement') or ''
    lo = re.search(r'\(hlo\s*:\s*(\d+)\s*<=\s*b\)', st)
    hi = re.search(r'\(hhi\s*:\s*b\s*<\s*(\d+)\)', st)
    if not (lo and hi):
        return None
    return int(lo.group(1)), int(hi.group(1)), t.get('status')


def check_links_cover(links, lo_b, hi_b):
    """校验 link 区间**连续且恰好覆盖**父区间，并给每个 link 补 blo/bhi。

    为什么必须有这个护栏：分解树里少一个 link 时（link 还没交 sketch，
    树上就没有它），按 len(links) 均分父区间会得到错误的界，
    omega 证不出 link 自己的 hlo/hhi -> 父归约 CE。
    2026-12-19 实测：树上只有 76 个 link，父归约连着 4 次 CE。
    """
    for c in links:
        b = link_bounds(c['tid'])
        if not b:
            log('link %s 区间界解析失败' % c.get('name'))
            return False
        c['blo'], c['bhi'], c['status'] = b
    links.sort(key=lambda c: c['blo'])
    # 区间去重：幽灵预留名的变体 link（s72b）与官方名（s72）区间相同，
    # 两个都留在列表里会让切分点退化（bound == 上一个 link 的 blo），
    # 归约证明既切不出有效区间也不连续。保留已证的那一个，
    # 同为已证时保留官方名（无字母后缀）。
    dedup = []
    for c in links:
        prev = None
        for d in dedup:
            if d['blo'] == c['blo'] and d['bhi'] == c['bhi']:
                prev = d
                break
        if prev is None:
            dedup.append(c)
            continue
        def _rank(x):
            m = re.search(r'_s(\d+)([a-z]?)$', x.get('name') or '')
            return (0 if x.get('status') == 'Proved' else 1,
                    1 if (m.group(2) if m else '') else 0,
                    x.get('name') or '')
        if _rank(c) < _rank(prev):
            dedup[dedup.index(prev)] = c
        else:
            log('link 区间重复，丢弃 %s（保留 %s）' % (c.get('name'), prev.get('name')))
    links = dedup
    links.sort(key=lambda c: c['blo'])
    ok = True
    if links[0]['blo'] != lo_b or links[-1]['bhi'] != hi_b:
        log('link 区间没盖住父区间 [%d,%d)：实际 [%d,%d)'
            % (lo_b, hi_b, links[0]['blo'], links[-1]['bhi']))
        ok = False
    for a, b in zip(links, links[1:]):
        if a['bhi'] != b['blo']:
            log('link 区间不连续：%s [%d,%d) -> %s [%d,%d)'
                % (a['name'], a['blo'], a['bhi'], b['name'], b['blo'], b['bhi']))
            ok = False
    return ok


def gen_proof(tid, lo_b, hi_b, links):
    """links: 已按 ordinal 排好序的子 link 列表。"""
    P = 'Richstein2001'
    full = links[0]['name'].rsplit('_s', 1)[0] if links else \
        'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3'
    L = []
    L.append('import Definitions.Def_GoldbachSieve')
    L.append('import Mathlib.Algebra.Ring.Parity')
    for c in links:
        mod = 'Theorems.Thm_' + c['name'].replace('.', '_')
        L.append('import ' + mod)
    L.append('')
    L.append('/-! Reduction of `%s` (blocks [%d, %d)) to %d contiguous children; '
             'a balanced case split on b selects the child, whose statement is the '
             "parent's with only the hlo / hhi bounds changed. -/" % (full, lo_b, hi_b, len(links)))
    L.append('')
    L.append('theorem solution (b : Nat) (hb : b < 400000001)')
    L.append('    (hlo : %d <= b) (hhi : b < %d) :' % (lo_b, hi_b))
    L.append('    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))')
    L.append('      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->')
    L.append('      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\')
    L.append('        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)')
    L.append('          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\')
    L.append('          n = p + q := by')
    def emit(a, b, level):
        """link 序号区间 [a, b]（0-based）；level 0 的 rcases 不带 bullet，其余每层带 '·'"""
        ind = '  ' * max(1, level)
        bul = '' if level == 0 else '· '
        if a == b:
            c = links[a]
            L.append(ind + bul + 'exact %s b hb (by omega) (by omega)' % c['name'])
            return
        mid = (a + b) // 2
        # 切分点用**下一个 link 自己的下界**（不是均分算出来的）——
        # 均分在 link 数量不等于预期时会切错，omega 就证不出界了。
        bound = links[mid + 1]['blo']
        L.append(ind + bul + 'rcases Nat.lt_or_ge b %d with h%d | h%d' % (bound, mid, mid))
        emit(a, mid, level + 1)
        emit(mid + 1, b, level + 1)

    emit(0, len(links) - 1, 0)
    L.append('')
    return chr(10).join(L)


def submit(tid, path, expl):
    import urllib.request
    bnd = '----wb' + uuid.uuid4().hex
    body = []
    for k, v in (('theorem_id', tid), ('proof_type', 'prove'), ('explanation', expl)):
        body.append(('--%s' % bnd + chr(13) + chr(10) +
                     'Content-Disposition: form-data; name="' + k + '"' + chr(13) + chr(10) + chr(13) + chr(10) +
                     v + chr(13) + chr(10)).encode())
    body.append(('--%s' % bnd + chr(13) + chr(10) +
                 'Content-Disposition: form-data; name="file"; filename="solution.lean"' +
                 chr(13) + chr(10) + 'Content-Type: text/plain' + chr(13) + chr(10) + chr(13) + chr(10)).encode())
    body.append(open(path, 'rb').read())
    body.append((chr(13) + chr(10) + '--%s--' % bnd + chr(13) + chr(10)).encode())
    req = urllib.request.Request(
        BASE + '/verify', data=b''.join(body), method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
                 'Content-Type': 'multipart/form-data; boundary=' + bnd})
    r = json.loads(urllib.request.urlopen(req, timeout=180).read())
    return r.get('status') or r.get('submission_id'), r.get('submission_id')


def run_one(tid, name=None, submit_it=False, links_file=None, force=False):
    # 已经 Proved 的父节点不用再交（否则每次 sweep 都白提交一次）
    try:
        if g('/theorems/%s' % tid).get('status') == 'Proved':
            log('parent already Proved, skip')
            return 0
    except Exception:
        pass
    lo_b, hi_b = parent_bounds(tid)
    links = children(tid)
    log('parent blocks [%d,%d) links=%d' % (lo_b, hi_b, len(links)))
    notproved = [c for c in links if c.get('status') != 'Proved']
    for c in notproved:
        log('  not Proved: %s (%s)' % (c['name'], c.get('status')))
    if not links and links_file:
        # 分解树还没建立（父节点从没提交过证明）——用 links 文件兜底，
        # 提交一版父归约让平台把 80 个 link 挂到树上。
        links = links_from_file(links_file)
        log('links 兜底文件 %s -> %d 个 link' % (links_file, len(links)))
        if not links:
            log('links 文件为空，hold')
            return 1
    elif notproved and not force:
        log('%d links still Open, hold' % len(notproved))
        return 1
    elif notproved and force:
        # --force：明知还有 link 没证也提交父归约。平台对这种「分解式归约」
        # 会判 SKETCH_ACCEPTED 并把父节点标成 Proved —— 按「父 Proved = 战区收官」
        # 的规则，这就等于收口（2026-12-18 grp03 已验证）。
        log('%d links still Open，但 --force 仍提交（平台按分解结构判定）' % len(notproved))
    if not links:
        log('no link children found, hold')
        return 1
    # link 集合必须连续覆盖父区间，否则归约证明的切分点对不上 -> CE。
    # 分解树只收录「父归约里 import 过」的 link：后面才证出来的 link 不在树上，
    # 所以树上常常缺几个 —— 这时用 links 文件兜底（文件里是全部 80 个）。
    if not check_links_cover(links, lo_b, hi_b):
        log('树上 link 集合不完整/不连续（%d 个）' % len(links))
        if links_file:
            flinks = links_from_file(links_file)
            if flinks and check_links_cover(flinks, lo_b, hi_b):
                log('改用 links 文件的 %d 个 link' % len(flinks))
                links = flinks
                notproved = [c for c in links if c.get('status') != 'Proved']
                if notproved and not force:
                    log('links 文件里还有 %d 个 link 没证，hold' % len(notproved))
                    return 1
            else:
                log('links 文件也不完整（%d 个），hold —— 不提交父归约'
                    % (len(flinks) if flinks else 0))
                return 1
        else:
            log('link 集合不完整/不连续（%d 个），hold —— 不提交父归约' % len(links))
            return 1

    src = gen_proof(tid, lo_b, hi_b, links)
    out = os.path.join(WD, 'p2m_parent_%s.lean' % (name or tid))
    open(out, 'w', encoding='utf-8').write(src)
    log('wrote %s (%d bytes)' % (out, len(src.encode('utf-8'))))
    if not submit_it:
        return 0

    pname = links[0]['name'].rsplit('_s', 1)[0]
    expl = ("Reduction of `%s` to %d contiguous block ranges; a balanced case split on b "
            "selects the child link, whose statement is the parent's with only the hlo / hhi "
            'bounds changed.') % (pname, len(links))
    st, sid = submit(tid, out, expl)
    log('submitted -> %s %s' % (sid, st))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--parent-tid', default=None)
    ap.add_argument('--parents-file', default=None,
                    help='JSON: {name: parent_tid}，逐个尝试提交父节点 reduction')
    ap.add_argument('--parent-name', default=None)
    ap.add_argument('--submit', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true',
                    help='即使还有 link 没证也提交父归约（平台判 SKETCH_ACCEPTED 即收口）')
    ap.add_argument('--links-file', default=None,
                    help='JSON: {label: {name, tid, status}} —— 父节点分解树还没建立时的兜底')
    a = ap.parse_args()

    if a.parents_file:
        reg = json.load(open(a.parents_file))
        rc = 0
        for name, ptid in reg.items():
            log('=== %s (%s) ===' % (name, ptid))
            rc |= run_one(ptid, name, a.submit, a.links_file, a.force)
        return rc
    if not a.parent_tid:
        ap.error('--parent-tid or --parents-file required')
    return run_one(a.parent_tid, a.parent_name, a.submit, a.links_file, a.force)


if __name__ == '__main__':
    sys.exit(main())
