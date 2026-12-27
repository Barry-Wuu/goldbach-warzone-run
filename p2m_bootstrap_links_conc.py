#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发建 20 link（唯一允许的 link 新建入口；旧版串行 links 阶段已从 prep 移除）。

背景：p2m_grp05_prep.py 旧 links 阶段是串行 for 循环（每个 link 等 publish job），
20 个 link 要跑很久（实测 15s/link → 5 分钟+），且默认 80 link 结构已淘汰。
本脚本复用 prep 的 link_prob/名字/statement/source（保证与平台挂树格式完全一致），
改用 ThreadPoolExecutor 并发提交，每建好一个就落盘 registry（防取消丢失）。

2026-12-23 起（用户要求）：默认仍建 20 link 结构，同时**兼容并吸收别人已设的 link**：
  - 先扫平台（父节点分解树 + 搜索补充）找出本 grp 区间内所有已存在的 link 节点，
    包括别人用后缀变体（s05b 等）建的、或已被他人证 Proved 的；
  - 只要其声明区间 [hlo, hhi) 与我们的 s<NN> 槽位区间一致就**直接吸收复用**（优先已 Proved 的），
    不重复建、不抢名字；吸收来的节点 label 仍记为干净的 s01..s20（保证 sweep 的 b0 计算正确），
    真实 theorem_name 记入 <grp>_link_names<tag>.json 供父归约 / link_nodes 使用。
  - 平台没有该区间节点的槽位才新建（plain → b → c ...）。

幂等与续跑：
  - registry 里已有 tid 的 link 直接跳过；
  - 先 find_tid 按名字查平台（前序被取消的 run 可能已提交但没落盘）；
  - submit 报 already exists 时轮询 find_tid（搜索索引滞后，24×8s）；
  - 仅当 plain 名报 already 且 find_tid 一直查不到（预留名坑）才回退 b 变体，
    避免瞬时失败误建重复区间。

用法（默认 part_8 grp01；参数走环境变量，便于依次打 grp02..grp25）：
  P2M_API_KEY=xxx P2M_GRP=grp01 P2M_PART=part_8 P2M_GRPBASE=57000000 \
  P2M_PARENT_TID=bff19d8a-0cf0-5652-a883-7ce5d97812a0 \
  P2M_NLINK=20 P2M_LINK_BLOCKS=2000 P2M_NCHUNK=100 P2M_CHUNK=20 P2M_TAG=p8 \
  python p2m_bootstrap_links_conc.py
"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_grp05_prep as prep

LOCK = threading.Lock()
MAX_WORKERS = int(os.environ.get('P2M_BOOT_WORKERS', '12'))


def log(*args):
    with LOCK:
        print('[bootstrap-links %s]' % time.strftime('%H:%M:%S'), *args, flush=True)


def load_json(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


def save_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def submit_one(prob, tag):
    """提交单个问题并等 publish job。返回 tid | 'ALREADY' | None。"""
    try:
        r = prep.post('/submit-problem', {'problems': [prob]})
    except Exception as e:
        log('%s submit FAILED %r' % (tag, repr(e)[:120]))
        return None
    errs = r.get('errors') or []
    if errs and any('already exists' in str(e) for e in errs):
        return 'ALREADY'
    jobs = r.get('jobs') or []
    if not jobs:
        # 新 API 可能直接回 theorem_id；否则当失败
        return r.get('theorem_id')
    jid = jobs[0].get('job_id')
    for _ in range(40):
        time.sleep(4)
        try:
            d = prep.g('/publish-jobs/%s' % jid)
        except Exception:
            continue
        st = d.get('status')
        if st == 'PUBLISHED':
            return d.get('theorem_id')
        if st in ('FAILED', 'ERROR'):
            log('%s publish FAILED: %s' % (tag, str(d.get('error_message', ''))[:120]))
            return None
    return None


def resolve_already(nm):
    """already exists 后按名字轮询找 tid（搜索索引滞后，最多 24×8s）。"""
    for _ in range(24):
        time.sleep(8)
        t = prep.find_tid(nm)
        if t:
            return t
    return None


def link_range_ok(tid, lo, hi):
    """同名节点是不是我们这次要的区间？

    2026-12-23 grp05 事故：平台上已有一条 80-link（500 块/link）流水线建了
    s01..s80，我们这边是 20-link（2000 块/link）结构。旧逻辑只要 find_tid 找到
    同名节点就照单全收，于是把 500 块的 link 当成 2000 块用 —— plan 里多出
    2200 条、link 区间断裂、父归约永远合不拢（link 数=0、todo=0，40 核空转）。
    现在必须校验区间，区间不符就当「名字被占」，换后缀名重建。
    """
    b = _bounds(tid)
    if not b:
        return False
    return b[0] == int(lo) and b[1] == int(hi)


def _bounds(tid):
    """读节点声明区间与状态 -> (lo, hi, status)。"""
    try:
        d = prep.g('/theorems/%s' % tid)
    except Exception:
        return None
    fs = d.get('formal_statement') or ''
    m = re.search(r'hlo\s*:\s*(\d+)\s*<=\s*b.*?hhi\s*:\s*b\s*<\s*(\d+)', fs, re.S)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), d.get('status')


BY_INTERVAL = {}   # {(lo, hi): [(full_name, tid, status), ...]} 平台已存在的候选 link
LINK_NAMES = {}    # {label: full_name} 吸收/新建后每个干净 label 对应的真实节点全名


def interval_candidates():
    """扫描平台上本 grp 前缀下、区间落在父区间内的所有已存在 link 节点。

    来源：父节点分解树 children（不依赖搜索索引）+ 搜索接口分页补充。
    覆盖别人建的后缀变体（s05b/s05c 等）以及同名节点。
    """
    lo_all, hi_all = prep.BASE, prep.BASE + prep.NLINK * prep.LINK_BLOCKS
    nodes = {}
    try:
        d = prep.g('/theorems/%s/decompositions' % prep.PARENT_TID)
        for dec in (d.get('decompositions') or []):
            if dec.get('deprecated_at'):
                continue
            for c in (dec.get('children') or []):
                nm, tid = c.get('theorem_name'), c.get('theorem_id')
                if nm and tid and nm.startswith(prep.PREFIX):
                    tail = nm[len(prep.PREFIX):]
                    if re.match(r'^s\d+[a-z]*$', tail):
                        nodes[nm] = tid
    except Exception as e:
        log('父节点分解树扫描异常 %r' % (repr(e)[:120],))
    q = '%s_s' % prep.GRP
    for off in (0, 100, 200):
        try:
            r = prep.g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (q, off))
        except Exception:
            break
        items = r.get('theorems') or []
        for t in items:
            nm, tid = t.get('theorem_name'), t.get('theorem_id')
            if nm and tid and nm.startswith(prep.PREFIX):
                tail = nm[len(prep.PREFIX):]
                if re.match(r'^s\d+[a-z]*$', tail):
                    nodes[nm] = tid
        if len(items) < 100:
            break

    by = {}
    pairs = sorted(nodes.items())

    def qone(kv):
        nm, tid = kv
        return (nm, tid) + (_bounds(tid) or (None, None, None))

    with ThreadPoolExecutor(max_workers=12) as ex:
        for nm, tid, lo, hi, st in ex.map(qone, pairs):
            if lo is None or hi is None:
                continue
            if lo < lo_all or hi > hi_all or hi <= lo:
                continue
            by.setdefault((lo, hi), []).append((nm, tid, st))
    log('平台已有候选 link 节点 %d 个、不同区间 %d 种（区间落在 [%d,%d) 内）'
        % (sum(len(v) for v in by.values()), len(by), lo_all, hi_all))
    return by


def pick_by_interval(cands, s):
    """从同区间候选里挑一个吸收：已 Proved 优先 > plain 本名 > 其它后缀变体。"""
    if not cands:
        return None
    plain = prep.link_name(s)
    return sorted(cands, key=lambda c: (0 if c[2] == 'Proved' else 1,
                                        0 if c[0] == plain else 1,
                                        len(c[0]), c[0]))[0]


NEEDS_SKETCH = {}   # {label: {...}}：节点已存在，但既无 children 也无 sketch


def link_health(tid):
    """体检：这个 link 节点有没有 chunk children、有没有 sketch 提交。

    2026-12-27 grp14 s07 事故：节点建出来了，却**从没提交过 sketch**，
    分解树上 0 个 chunk children —— 它的 250 个 chunk 永远注册不上，
    父节点永远 Open。而 one() 命中同区间已有节点就「吸收」返回、不会再提
    任何东西，于是没有任何 workflow 会再碰它。
    返回 (n_children, n_sketch)；查询失败时对应项为 None。
    """
    kids = None
    try:
        d = prep.g('/theorems/%s/decompositions' % tid)
        n = 0
        for dec in (d.get('decompositions') or []):
            n = max(n, len([c for c in (dec.get('children') or []) if c.get('theorem_name')]))
        kids = n
    except Exception:
        pass
    ns = None
    try:
        subs = prep.g('/theorems/%s/submissions?limit=20' % tid).get('submissions') or []
        ns = len([s for s in subs
                  if s.get('status') in ('SKETCH_ACCEPTED', 'ACCEPTED', 'PENDING')])
    except Exception:
        pass
    return kids, ns


def note_existing(label, nm, tid):
    """复用/命中已有 link 节点时做一次体检。

    没有 children 也没有 sketch 的，记进 needs_sketch 清单并报警：
    sweep 那边（p2m_sweep.sketch_missing）负责真正补投 sketch，
    清单只是让「节点在、义务不在」这件事可见，而不是无声卡死。
    """
    kids, ns = link_health(tid)
    if kids == 0 and (ns or 0) == 0:
        with LOCK:
            NEEDS_SKETCH[label] = {'tid': tid, 'name': nm, 'children': kids, 'sketch': ns}
        log('!! %s：节点已存在但 0 个 chunk children、也没有 sketch 提交（tid %s）'
            ' —— 需 sweep 补投 sketch，否则该 link 永远收不了口' % (label, tid))
    return kids, ns


def one(s):
    label = 's%02d' % s
    lo = prep.link_b0(s)
    hi = lo + prep.LINK_BLOCKS
    # 1) 吸收平台上已有的同区间 link（任何人建的、任何后缀）
    hit = pick_by_interval(BY_INTERVAL.get((lo, hi), []), s)
    if hit:
        nm, tid, st = hit
        with LOCK:
            LINK_NAMES[label] = nm
        note_existing(label, nm, tid)
        return label, tid, 'absorbed(%s)%s' % (nm[len(prep.PREFIX):], ':' + st if st else '')
    # 2) 平台无同区间节点 → 新建，名字后缀阶梯 plain -> b -> c ...
    for suf in ('', 'b', 'c', 'd', 'e'):
        nm = prep.link_name(s, suf)
        t = prep.find_tid(nm)
        if t:
            if link_range_ok(t, lo, hi):
                with LOCK:
                    LINK_NAMES[label] = nm
                note_existing(label, nm, t)
                return label, t, ('found' if not suf else 'found-' + suf)
            log('%s: 同名节点区间不符（期望 [%d,%d)），换后缀' % (nm, lo, hi))
            continue
        r = submit_one(prep.link_prob(s, suf), 'link ' + nm)
        if r == 'ALREADY':
            t = resolve_already(nm)
            if t:
                if link_range_ok(t, lo, hi):
                    with LOCK:
                        LINK_NAMES[label] = nm
                    note_existing(label, nm, t)
                    return label, t, ('found-after-already' if not suf else 'found-after-already-' + suf)
                log('%s: already 的节点区间也不符，换后缀' % nm)
                continue
            log('%s: 名字被占且查不到节点，试下一个后缀' % nm)
            continue
        if r:
            with LOCK:
                LINK_NAMES[label] = nm
            return label, r, ('created' if not suf else 'created-' + suf)
        log('%s: 提交失败' % nm)
    return label, None, 'failed'


def main():
    links = load_json(prep.LINKS)
    log('registry=%s 已有 link=%d；并发建 %d link（workers=%d，%d 块/link）'
        % (os.path.basename(prep.LINKS), len(links), prep.NLINK, MAX_WORKERS, prep.LINK_BLOCKS))

    # 2026-12-23 grp05 教训：登记里可能残留**别的切分**建的同名 link（如 2000 块的
    # s06b，而现在是 500 块/link 的 80-link 结构）。旧逻辑「登记里有 s06b 就当 s06 建好了」，
    # 会让 plain s06 永远不补，父归约的区间链就断在这里。
    # 改成：每个 link 都重新按**区间**核对（one() 内部 find_tid + link_range_ok），
    # 对不上就另建后缀名，登记整个重建。
    global BY_INTERVAL, LINK_NAMES
    BY_INTERVAL = interval_candidates()
    LINK_NAMES = {}
    saved = {}
    todo = list(range(1, prep.NLINK + 1))
    log('待建/待吸收：%d 个 link（先吸收同区间已有节点，缺口才新建）' % len(todo))

    fails = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(one, s): s for s in todo}
        for f in as_completed(futs):
            label, tid, how = f.result()
            if tid:
                with LOCK:
                    saved[label] = tid
                    save_json(prep.LINKS, saved)
            else:
                fails.append(label)
            log('%s: %s %s' % (label, how, tid or ''))

    # open_links（新节点全是 Open）+ parent_tids
    openl = {}
    for lab, tid in sorted(saved.items()):
        try:
            st = prep.g('/theorems/%s' % tid).get('status')
        except Exception:
            st = None
        if st != 'Proved':
            openl[lab] = tid
    save_json(prep.OPEN_LINKS, openl)
    save_json(prep.PARENTS, {prep.GRP: prep.PARENT_TID})
    # label -> 真实 theorem_name（吸收来的可能是 s05b，link_nodes / 父归约 import 必须用它）
    nm_path = os.path.join(WD, '%s_link_names%s.json' % (prep.GRP, prep._suf))
    save_json(nm_path, LINK_NAMES)
    # 「节点在、义务不在」的 link（0 children + 无 sketch）：写机读清单，
    # sweep 那边的 sketch_missing 负责真正补投；清单让这件事不再无声。
    ns_path = os.path.join(WD, '%s_link_needs_sketch%s.json' % (prep.GRP, prep._suf))
    save_json(ns_path, NEEDS_SKETCH)
    if NEEDS_SKETCH:
        log('!! needs_sketch：%s（已写 %s）—— 这些 link 节点已存在但既无 chunk children '
            '也无 sketch 提交，需要 sweep 补投 sketch'
            % (', '.join(sorted(NEEDS_SKETCH)), os.path.basename(ns_path)))
    log('DONE links=%d/%d open=%d failed=%s' % (len(saved), prep.NLINK, len(openl), fails))
    if fails or len(saved) < prep.NLINK:
        sys.exit(1)


if __name__ == '__main__':
    main()
