#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp17 战区清扫器：在 CI 侧找出仍待办的 chunk，输出动态矩阵给后续 job。

流程：
  1. 从 publish-jobs / compact 视图补齐已发布 chunk 的 theorem_id
  2. 查询平台状态，挑出仍 Open 的 chunk（排除正在其它 run 里跑的）
  3. 顺带给「25 个 chunk 全部已发布、且 sketch 未被接受」的 link 补交 sketch
  4. 输出 plan_run.json = {matrix: [{key, tid, b0}], plan: {...}}

用法: python p2m_sweep.py [--max N]
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.error

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
from p2m_ci_api import g, post, patch, token, active_children, active_entry

REPO = 'Barry-Wuu/goldbach-warzone-run'
IDS = os.path.join(WD, os.environ.get('P2M_IDS_FILE', 'all_grp17_ids.json'))
PLAN = os.path.join(WD, os.environ.get('P2M_PLAN_FILE', 'chunk_plan_grp17.json'))
LINKS = os.path.join(WD, os.environ.get('P2M_LINKS_FILE', 'open_links_grp17.json'))
OUT = os.path.join(WD, 'plan_run.json')
GRP = os.environ.get('P2M_GRP', 'grp17')
PART = os.environ.get('P2M_PART', 'part_3')
GRPBASE = int(os.environ.get('P2M_GRPBASE', '52640000'))
CHUNK = int(os.environ.get('P2M_CHUNK', '20'))
# 每 link 的 chunk 数 / 块数：兼容模式 —— 优先用 p8_struct_<grp>.json（bootstrap
# 探测平台已有切分后写入），其次环境变量，最后平台探测/默认。
# 2026-12-23 grp05 事故：平台上是 80 link × 500 块，硬编码 20/100/2000 会错位。
import p2m_p8_struct as _pstruct
_STRUCT = _pstruct.resolve(GRP, GRPBASE, part=PART, chunk=CHUNK)
NCHUNK = int(_STRUCT['nchunk'])
LINK_BLOCKS = int(_STRUCT['link_blocks'])
NLINK = int(_STRUCT['nlink'])
# 本轮算好的 chunk 状态表：写盘给 dispatch 复用（同一轮不必查两遍平台）
STATUS_CACHE = {}


def log(*a):
    print('[sweep %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def key_of(name):
    m = re.search(r'_k(\d+[a-z]?)$', name)
    return m.group(1) if m else None


def collect_ids(ids):
    # 只接受与本地 ids 文件 key 格式一致的 key。ids key 是 0001b..2000b
    # （纯数字+b；k 只在 theorem 名里做分隔符，key_of 正则不计入）。
    # 平台 q 检索/全局 publish-jobs 会混入：
    #   - 旧版无后缀幽灵占位 / 跨 part 节点（key_of 提取纯数字 1818）
    #   - 旧命名 ids key 曾误带 k 前缀（提取 k0001b）
    # 若全收进来，dispatch 的 int(k.rstrip('b')) 会在非 ####b 的 key 上崩。
    # 严格条件：纯数字 + 可选单字母后缀，且后缀风格与本地一致。
    old = [k for k in ids if re.fullmatch(r'\d+[a-z]?', k)]
    require_suffix = bool(old) and len([k for k in old if re.search(r'[a-z]$', k)]) > len(old) / 2

    def acceptable(k):
        if not k or not re.fullmatch(r'\d+[a-z]?', k):
            return False
        has_suffix = bool(re.search(r'[a-z]$', k))
        return has_suffix == require_suffix

    for off in range(0, 1200, 100):
        try:
            r = g('/publish-jobs?limit=100&offset=%d' % off)
        except Exception:
            break
        jl = r.get('publish_jobs', []) or []
        for j in jl:
            nm = j.get('theorem_name') or ''
            if '%s_%s_k' % (PART, GRP) in nm and j.get('theorem_id'):
                k = key_of(nm)
                if acceptable(k):
                    ids[k] = j['theorem_id']
        if len(jl) < 100:
            break
    for q in ['%s_%s_k1' % (PART, GRP), '%s_%s_k13' % (PART, GRP), '%s_%s_k15' % (PART, GRP),
              '%s_%s_k17' % (PART, GRP), '%s_%s_k19' % (PART, GRP)]:
        for off in (0, 100):
            try:
                r = g('/theorems?limit=100&offset=%d&view=compact&q=%s' % (off, q))
            except Exception:
                break
            ts = r.get('theorems', []) or []
            for t in ts:
                nm = t.get('theorem_name') or ''
                if '%s_%s_k' % (PART, GRP) in nm:
                    k = key_of(nm)
                    if acceptable(k):
                        ids[k] = t.get('theorem_id') or t.get('id')
            if len(ts) < 100:
                break
    return ids


def busy_chunks():
    """正在其它 run 里跑的 chunk（避免重复投递）。"""
    busy = set()
    h = {'User-Agent': 'x', 'Accept': 'application/vnd.github+json'}
    tok = os.environ.get('GITHUB_TOKEN', '')
    if tok:
        h['Authorization'] = 'Bearer ' + tok
    try:
        wffile = os.environ.get('P2M_BUSY_WORKFLOW', 'chunks-grp17.yml')
        req = urllib.request.Request(
            'https://api.github.com/repos/%s/actions/workflows/%s/runs?per_page=6' % (REPO, wffile),
            headers=h)
        runs = json.loads(urllib.request.urlopen(req, timeout=60).read())
        for r in runs.get('workflow_runs', []):
            if r.get('status') not in ('queued', 'in_progress'):
                continue
            try:
                req2 = urllib.request.Request(
                    'https://api.github.com/repos/%s/actions/runs/%s/jobs?per_page=100' % (REPO, r['id']),
                    headers=h)
                jl = json.loads(urllib.request.urlopen(req2, timeout=60).read()).get('jobs', [])
                for j in jl:
                    if j.get('status') in ('queued', 'in_progress'):
                        m = re.search(r'%s_k(\d+[a-z]?)' % re.escape(GRP), j.get('name', ''))
                        if m:
                            busy.add(m.group(1))
            except Exception:
                pass
    except Exception as e:
        log('busy check failed:', repr(e)[:120])
    return busy


def link_children(tid):
    """link 的 chunk 子节点：取子节点最多的那份 decomposition。"""
    try:
        r = g('/theorems/%s/decompositions' % tid)
    except Exception:
        return []
    best = []
    for d in r.get('decompositions') or []:
        # 分解树第 0 个孩子通常是定义根（只有 definition_id，没有 theorem_name），
        # 必须滤掉，只留 chunk 定理。
        kids = [k for k in (d.get('children') or []) if k.get('theorem_name')]
        if len(kids) > len(best):
            best = kids
    return best


def prefix():
    return ZSEG.prefix_full(PART, GRP)


_BLOCK_IDX = {}


def _block_index():
    """区块索引（本地缓存；sweep 每轮增量刷新后落盘）。"""
    global _BLOCK_IDX
    if not _BLOCK_IDX:
        try:
            import p2m_block_search as BS
            _BLOCK_IDX = BS.load(os.environ.get('P2M_BLOCK_INDEX', 'block_index.json')) or {}
        except Exception as e:
            log('block index load failed: %r' % (repr(e)[:100],))
            _BLOCK_IDX = {}
    return _BLOCK_IDX


def prefer_plain_chunks(items):
    """同一区间的平行节点里挑该用的那个。

    规则（2026-12-24 用户要求：有无 b 节点优先吸收或证明）：
      * 区间上已有 Proved 的平行节点 -> 用它（吸收，不必再证一遍）；
      * 否则优先用**无后缀**的节点（k0788 而不是 k0788b）——已经有的节点不用重建；
      * 都没有就沿用原来挂着的节点。
    """
    try:
        import p2m_block_search as BS
    except Exception:
        return items
    idx = _block_index()
    if not idx:
        return items
    out = []
    for it in items:
        b0 = it.get('b0')
        if b0 is None:
            out.append(it)
            continue
        pick = BS.preferred_node(idx, int(b0), int(it.get('nb') or CHUNK))
        if pick and pick.get('name'):
            nm = BS.swap_variant(it.get('name'), pick['name'])
            if nm != it.get('name'):
                it = dict(it)
                it['name'] = nm
                it['tid'] = pick.get('tid') or it.get('tid')
                if pick.get('status'):
                    it['status'] = pick['status']
        out.append(it)
    return out


def desired_imports(items):
    """sketch 应该 import 的模块集合（Thm_ 后缀形式，与内容里的 import 行可比）。"""
    out = set()
    for it in items:
        use = it.get('proved_by') or it.get('name')
        if not use:
            continue
        if '.' not in use:
            use = 'Richstein2001.' + use
        out.add(use.replace('.', '_'))
    return out


def sketch_imports(content):
    """sketch 内容里 import 的模块集合。"""
    out = set()
    for line in (content or '').splitlines():
        line = line.strip()
        if line.startswith('import Theorems.Thm_'):
            out.add(line[len('import Theorems.Thm_'):])
    return out


def retire_abandoned(old_sid, keep_imports, tid, cap=60):
    """撤旧 sketch 之后，把「旧 import 清单里有、新清单不用」的节点退役。

    这些就是同一区间的重复副本（例如 b 变体）——留着它们，分解树里就一直
    挂着两套 children，link 的义务口径变糊（平台按「被 import 的子节点全部
    Proved」收口，撤旧只是把旧那套从义务里摘掉，节点本身还在）。

    退役用的是平台官方的可逆弃用（PATCH /theorems/<tid> deprecated=true），
    节点的证明状态不变；需要时可以再 PATCH 回来。

    cap 是每轮每条 link 的上限：sweep 步骤有 30 分钟硬超时，
    一轮退役上百个节点会把派工挤掉（剩下的下轮继续，不影响推进）。
    """
    content = fetch_solution(old_sid)
    gone = sketch_imports(content) - set(keep_imports or ())
    if not gone:
        return 0
    name2tid = {}
    try:
        dec = (g('/theorems/%s/decompositions' % tid) or {}).get('decompositions') or []
    except Exception:
        dec = []
    for e in dec:
        for c in e.get('children') or []:
            nm = c.get('theorem_name')
            if nm and c.get('theorem_id'):
                name2tid[nm.replace('.', '_')] = c['theorem_id']
    targets = []
    for gi in sorted(gone):
        if len(targets) >= cap:
            break
        tv = name2tid.get(gi)
        if tv:
            targets.append((gi, tv))
    if not targets:
        return 0
    # 并发退役：串行的话每个节点 ~1 s，一条 link 上百个就把 sweep 步骤拖到超时。
    from concurrent.futures import ThreadPoolExecutor

    def one(t):
        gi, tv = t
        try:
            patch('/theorems/%s' % tv, {'deprecated': True})
            return 1
        except Exception as e:
            log('retire %s 失败 %r' % (gi[-24:], repr(e)[:80]))
            return 0

    with ThreadPoolExecutor(max_workers=8) as ex:
        n = sum(ex.map(one, targets))
    return n


def fetch_solution(sid):
    """取某次提交的内容（用于比较 import 清单）。"""
    if not sid:
        return ''
    try:
        d = g('/submissions/%s/solution' % sid)
    except Exception:
        return ''
    return (d or {}).get('content') or ''


_PLAN_CHUNKS = {}


def _plan_chunks():
    """plan 文件里的 chunk 登记：{k(整数): entry}。ids 缺号时的兜底来源。

    plan 由 prep / dispatch 维护，记录每个 chunk 的 b0 / name / tid / link；
    ids 文件偶尔会少一条（写回时那一条的 publish job 没在平台上落地，
    名字搜不到 tid，就被静默丢掉），这时 link 的 chunk 集合就凑不齐 ->
    sketch 永远投不出去 -> link 永远 Open。
    """
    global _PLAN_CHUNKS
    if _PLAN_CHUNKS:
        return _PLAN_CHUNKS
    out = {}
    try:
        d = json.load(open(PLAN, encoding='utf-8'))
    except Exception as e:
        log('plan 兜底读取失败: %r' % (repr(e)[:100],))
        d = {}
    for key, ent in (d or {}).items():
        if not isinstance(ent, dict) or not ent.get('tid'):
            continue
        m = re.search(r'_k(\d+)(b?)$', key)
        if not m:
            continue
        k = int(m.group(1))
        isb = bool(m.group(2))
        cur = out.get(k)
        if cur is not None and (not cur.get('_isb') or isb):
            continue          # 已有 plain（或同优先级）就不换
        e2 = dict(ent)
        e2['_isb'] = isb
        out[k] = e2
    _PLAN_CHUNKS = out
    log('plan 兜底索引：%d 个 chunk 登记' % len(out))
    return out


def expected_chunks(label, tid, ids):
    """link 的 25 个 chunk。

    优先用分解树（link 交过 sketch 后才有）；分解树为空时按命名规律合成 ——
    首批建 link 时还没交过 sketch，分解树是空的，靠合成才能继续。
    plain 名字若被平台预留却从未发布（发布期磁盘满那次事故的残留），
    就改用同块的 b 变体节点。
    """
    # 标签可能是 's05'，也可能是 b 变体 's05b'（平台里 plain 名字被预留时用）
    s = int(re.sub(r'[^0-9]', '', label))
    first = 1 + (s - 1) * NCHUNK
    out = []
    for c in active_children(tid):
        nm = c.get('theorem_name') or ''
        m = re.search(r'_k(\d+[a-z]?)$', nm)
        if m:
            out.append({'name': nm, 'k': m.group(1), 'status': c.get('status'),
                        'tid': c.get('theorem_id'),
                        # 记下**树上当前挂着那个节点**的名字与状态：换装判据要拿它
                        # 和「吸收口径下该用的节点」对比（见 need_plain_upgrade）。
                        'cur_name': nm, 'cur_status': c.get('status'),
                        'b0': GRPBASE + (int(m.group(1).rstrip('b')) - 1) * CHUNK})
    if len(out) != NCHUNK:
        out = []
        # ids 缺号时从 plan 兜底（plan 记着每个 chunk 的 b0/name/tid/link）。
        # 2026-12-27 grp14 事故：all_grp14_ids_p11.json 少了一条 1665（prep 写回时
        # 那一条的 publish job 静默失败、名字搜不到 tid，被**静默丢掉**），
        # 于是 s07 只凑齐 249/250 个 chunk -> 下面 sketch_missing 的
        # len(items) < NCHUNK 判定成立 -> s07 的 sketch 永远不投 ->
        # s07 的 children 恒为 0 -> 父节点永远 Open。
        # 现在 ids 缺号会退到 plan 再找一次，plan 也缺才报出来（不再无声）。
        plan_by_k = _plan_chunks()
        n_plan = 0
        for i in range(NCHUNK):
            k = first + i
            # ids 的 key 是节点名里的数字段（补零形如 '0026'），
            # 但历史文件里也存过不补零的，这里两种都试。
            for cand in ('%04d' % k, '%04db' % k, str(k), str(k) + 'b'):
                if cand in ids:
                    out.append({'name': prefix() + 'k' + cand, 'k': cand,
                                'status': None, 'tid': ids.get(cand),
                                'b0': GRPBASE + (k - 1) * CHUNK})
                    break
            else:
                pe = plan_by_k.get(k)
                if pe and pe.get('tid'):
                    n_plan += 1
                    out.append({'name': pe.get('name') or (prefix() + 'k%04d' % k),
                                'k': '%04d' % k,
                                'status': None, 'tid': pe.get('tid'),
                                'b0': pe.get('b0') or (GRPBASE + (k - 1) * CHUNK)})
        if n_plan:
            log('link %s：%d 个 chunk 的 ids 缺号，已用 plan 兜底' % (label, n_plan))
    # 同区间的平行节点：优先用「无 b」的那个（已证就吸收，没证就证它）。
    return prefer_plain_chunks(out)


def split_registry():
    # 被拆成两个 10 块半节点的 chunk。
    # 出洞的 20 块 chunk 在宽池模板下装不进 1 MB 上限，拆成两个半节点后
    # 就能用 ext4 宽池把洞补上。link 的归约证明随之从 25 个分支变成 26 个。
    # 2026-12-19: 默认值写死 grp04 会让 grp05 的 link 归约读到别区的拆块表 ——
    # 被拆过的 chunk 仍按 20 块整节点归约，那个节点永远证不出来，link 永远收不了口。
    # 2026-12-23: 文件名还得跟 part 对上。auto_split 写的是 split_chunks_<grp>p<part#>.json
    # （ZONE=grp04p8 -> split_chunks_grp04p8.json），而 split_chunks_<grp>.json 是别的 part
    # 留下的旧文件：grp04 那份是 part_3 的（b0 整整差 5,000,000）。part_8 的 grp04 读到它，
    # 把 k1594 换成了 part_3 的半节点 -> by_cases 链在 57151860-57151879 出现 20 块空洞，
    # 平台每次都判 CE（2026-12-23 实测 grp04 的 s16 连吃 10 个 CE）。
    # 现在按 part 优先取、找不到才回退旧名；回退也安全，因为 expand_split 会校验 b0。
    zone = GRP if not PART else (GRP + PART.replace('part_', 'p'))
    names = [zone] if zone == GRP else [zone, GRP]
    for nm in names:
        p = os.path.join(WD, os.environ.get('P2M_SPLIT_FILE', 'split_chunks_%s.json' % nm))
        try:
            reg = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if reg:
            log('split 表: %s（%d 条）' % (os.path.basename(p), len(reg)))
        return reg
    return {}


def expand_split(items):
    # 把被拆过的 chunk 换成两个 10 块半节点（其它 chunk 原样）。
    reg = split_registry()
    out = []
    for it in items:
        k = str(it.get('k') or '')
        try:
            kn = int(k.rstrip('b'))
        except Exception:
            kn = 0
        ent = reg.get(str(kn)) if reg else None
        if ent:
            # 登记表的 b0 必须等于本战区里该 chunk 应有的 b0，否则这份表是别的 part 的残留。
            # 2026-12-23: part_8 的 grp04 读到 part_3 的拆块表，k1594 被换成 b0=52151860 的
            # 半节点，by_cases 链直接跳回 500 万块之前 -> 平台判 CE。这里按 b0 挡掉。
            want = GRPBASE + (kn - 1) * CHUNK
            got = int(ent.get('b0') or 0)
            if got != want:
                log('split 表 k%s 的 b0=%d 与本战区应有值 %d 不符（别的 part 的残留？），忽略'
                    % (kn, got, want))
                ent = None
        if not ent:
            it['nb'] = CHUNK
            out.append(it)
            continue
        for i, h in enumerate(ent.get('halves') or []):
            out.append({'name': h.get('name'), 'k': '%sb_h%d' % (k, i + 1),
                        'status': None, 'tid': h.get('tid'),
                        'b0': int(h.get('b0')), 'nb': int(h.get('nb') or 10)})
    return out


def proved_cache():
    p = os.path.join(WD, os.environ.get('P2M_PROVED_CACHE', 'proved_cache_%s.json' % GRP))
    try:
        return json.load(open(p))
    except Exception:
        return {}


def chunk_status(items):
    """取 chunk 状态。

    关键：判定「已证」不能只看 plan 里那一个节点的 status。同一段区块在平台上
    常有多份平行节点（grp20_v2_k1943 与 grp20_k1943），父节点的分解树只挂一份，
    其余不在树里。只看单个节点会把对方已证的区块误判成待证，重复证明白吃核验额度。

    所以除了查节点本身，还用**区间标题检索**（p2m_block_search）核对：
    该区间是否已有别的 Proved 节点命中。命中则该 chunk 视为已证。
    """
    cache = proved_cache()
    st = {}
    todo = []

    for it in items:
        k = it['k']
        if it.get('status'):
            st[k] = it['status']
        elif k in cache:
            st[k] = 'Proved'
        else:
            todo.append(it)
    if todo:
        from concurrent.futures import ThreadPoolExecutor
        def q(it):
            try:
                return it['k'], g('/theorems/' + it['tid']).get('status')
            except Exception:
                return it['k'], None
        with ThreadPoolExecutor(max_workers=10) as ex:
            for k, s in ex.map(q, todo):
                st[k] = s
                STATUS_CACHE[k] = s
    # 区块级兜底：按区间标题检索，看这段区块是否已被别的（平行）节点证过。
    # 命中就把该 chunk 视为已证，并在 items 上标注覆盖者名字。
    try:
        import p2m_block_search as BS
        idx = BS.load(os.environ.get('P2M_BLOCK_INDEX', 'block_index.json'))
        if idx:
            for it in items:
                if st.get(it['k']) == 'Proved':
                    continue
                b0 = it.get('b0')
                if b0 is None:
                    continue
                ok, cname = BS.covered_by_proved(idx, int(b0), CHUNK)
                if ok:
                    st[it['k']] = 'Proved'
                    it['proved_by'] = cname
    except Exception as e:
        log('block search fallback failed: %r' % (e,))
    # 汇总本轮查到的状态，供 dispatch 复用（同轮不必再查一遍平台）
    for it in items:
        STATUS_CACHE[it['k']] = st.get(it['k'])
    return st


def check_chain(items, b0):
    """校验 by_cases 的块区间链：必须严格连续、单调递增、正好覆盖本 link 区间。

    链一旦有洞（跳到别的区间的块号），线上的 omega 义务（¬(b < 下一个界)）就证不出来，
    平台直接判 CE：'omega could not prove the goal' + 一个反例区间。
    2026-12-23 实测：part_8 的 grp04 s16 因为读到了 part_3 的拆块表，
    链在 57151860-57151879 断了 20 块，连吃 10 个 CE。所以提交前必须本地挡掉，
    别拿平台当调试器。
    """
    want = b0
    for i, it in enumerate(items):
        got = int(it.get('b0') or 0)
        if got != want:
            return '第 %d 段起点 %d，应为 %d' % (i, got, want)
        want += int(it.get('nb') or CHUNK)
    total = b0 + NCHUNK * CHUNK
    if want != total:
        return '覆盖到 %d，应为 %d' % (want, total)
    return None


# ---------------- 吸收别人已设的 link（外部已 Proved link 段） ----------------
import p2m_ext_links as EXT


def external_proved_segments():
    return EXT.external_proved_segments(
        g, GRP, PART, GRPBASE, NLINK, LINK_BLOCKS, CHUNK,
        parent_tid=os.environ.get('P2M_PARENT_TID', '').strip())


def merge_external_segments(items, b0, span, ext, exclude_tid=None):
    return EXT.merge_external_segments(items, b0, span, ext, chunk=CHUNK, exclude_tid=exclude_tid)


def covered_by_external(b0c, nbc, ext):
    return EXT.covered_by_external(b0c, nbc, ext)


def balanced_lines(items):
    """link 归约 sketch 的证明体：平衡二叉派发 b -> 唯一 chunk。

    为什么不用扁平 by_cases 链（2026-12-24 实测）：
      * 扁平链的证明项是 O(n²)（每一步 exact 都把剩下的链塞进 else 分支），
        250 个 chunk 的 link 在平台上直接 CE；
      * 平衡二叉树的证明项是 O(n)、深度只有 log2(n)（250 个 chunk -> 8 层），
        每个分支都很小，平台侧编译/展开都轻。

    真正的瓶颈是 **import 编译**（每 link 挂 250 个 chunk 模块 ≈ 130~150 s，
    平台硬上限 300 s），所以 link 数取 8（250 chunk/link）——见 LINK_COUNT_BUDGET.md。

    叶子处调用 chunk 定理：exact <chunk> b hb (by omega) (by omega) n hn。
    两个 omega 分别证 hlo/hhi：路径上每层的 b < M 或 M <= b 都在上下文里，
    加上父节点的 hlo/hhi，omega 能算出该 chunk 的区间条件。
    """
    lines = ['  intro n hn']
    xs = sorted(items, key=lambda it: int(it.get('b0') or 0))

    def rec(lo, hi, depth, indent):
        if hi - lo == 1:
            it = xs[lo]
            lines.append('%s· exact %s b hb (by omega) (by omega) n hn'
                         % (' ' * indent, it.get('use_name') or it['name']))
            return
        mid = (lo + hi) // 2
        bound = xs[mid]['b0']
        lines.append('%s· rcases Nat.lt_or_ge b %d with h%d | h%d'
                     % (' ' * indent, bound, depth, depth))
        rec(lo, mid, depth + 1, indent + 2)
        rec(mid, hi, depth + 1, indent + 2)

    rec(0, len(xs), 0, 2)
    return lines


def need_plain_upgrade(cur_imports, want, items=None):
    """当前生效的 sketch 该不该换成新的 import 清单。

    **两种**差异要换（2026-12-24 盯出来的两类漂移）：
      1) 目标清单用 plain、当前用 b -> 要换（用户要求：优先无 b 节点）；
      2) 目标清单用 b(Proved)、当前用 plain(Open) -> 要换（**吸收**同区间
         已被证过的平行节点）。
         2026-12-24 实测（part_6 grp25 s13/s14）：同一区间的 b 节点先被证完，
         我们树上挂的 plain 节点从创建起一次都没被提交过 —— 派工的区块守卫
         看到「区间已有 Proved 节点」就跳过 plain，这个义务永远证不掉，
         link 永远收不了口（s13 15 个 + s14 93 个节点卡了 27 分钟零派工）。
         换成 import 已证的 b 节点，link 当轮就能收口。

    **不**换的情况：目标清单用 b、当前用 plain，但 plain 自己已 Proved ——
    现在这份照样能收口，换来换去永远收敛不了（2026-12-24 的教训）。
    """
    def variants(imps):
        out = {}
        for gi in imps or ():
            m = re.search(r'_k(\d+)(b?)$', gi)
            if m:
                out[str(int(m.group(1)))] = m.group(2)
        return out
    cv = variants(cur_imports)
    wv = variants(want)
    # want 侧（吸收口径下该用的那个）的状态 + 当前树上节点的状态
    wstat, cstat = {}, {}
    for it in items or ():
        try:
            k = str(int(str(it.get('k') or '0').rstrip('b')))
        except Exception:
            continue
        if it.get('status'):
            wstat[k] = it['status']
        if it.get('cur_status'):
            cstat[k] = it['cur_status']
    for k, var in wv.items():
        cur = cv.get(k)
        if cur is None or cur == var:
            continue
        if var == '' and cur == 'b':
            return True
        if var == 'b' and cur == '':
            if wstat.get(k) == 'Proved' and cstat.get(k) != 'Proved':
                log('k%s：树上挂的是 plain(Open)，但同区间 b 节点已证 -> 吸收 b（否则义务证不掉）' % k)
                return True
    return False


def sketch_missing(links, ids):
    """给「25 个 chunk 全部 Proved、且 sketch 未被接受/在飞」的 link 交 sketch。

    跳过规则：
      * link 已证            -> 跳过
      * chunk 节点还没建齐    -> 跳过（等节点；**不等叶子证完**）
      * sketch 已 ACCEPTED/SKETCH_ACCEPTED -> 跳过
      * sketch 在飞 PENDING  -> 跳过（不重复投）
    """
    done = {}
    try:
        ext_segs = external_proved_segments()
    except Exception as e:
        log('external_proved_segments failed: %r' % (repr(e)[:100],))
        ext_segs = []
    for label, tid in sorted(links.items()):
        # 标签可能是 's05'，也可能是 b 变体 's05b'
        s = int(re.sub(r'[^0-9]', '', label))
        try:
            node = g('/theorems/' + tid)
        except Exception:
            continue
        if node.get('status') == 'Proved':
            done[label] = 'proved'
            continue
        try:
            subs = g('/theorems/%s/submissions?limit=20' % tid).get('submissions', []) or []
        except Exception:
            continue
        acc_all = [x for x in subs if x.get('status') in ('SKETCH_ACCEPTED', 'ACCEPTED')]
        # 已撤旧的 sketch 不再是「生效的那份」——它不再是义务，也不该再参与
        # 「要不要换 sketch」的判断，否则换过一次之后永远换不动第二次。
        acc = [x for x in acc_all if not x.get('deprecated_at')]
        pend = [x for x in subs if x.get('status') == 'PENDING']
        items = expand_split(expected_chunks(label, tid, ids))
        b0 = GRPBASE + (s - 1) * LINK_BLOCKS
        span = NCHUNK * CHUNK
        first_k = 1 + (s - 1) * NCHUNK
        # 吸收外部已 Proved link 段（别人已证好的区间直接 exact 外部定理，不再等/证其中 chunk）。
        # 若合并失败（区间不能连续覆盖）或 chunk 本身不齐且无吸收，走原护栏跳过。
        try:
            merged = merge_external_segments(items, b0, span, ext_segs, exclude_tid=tid)
        except Exception as e:
            log('absorb ext failed %s: %r' % (label, repr(e)[:100]))
            merged = None
        # 2026-12-23 grp08 事故：本地 chunk 全被外部已证段覆盖而跳过创建时 items=0、
        # merged[1](absorbed) 也为空，但 merged[0] 全为外部已证段且已连续覆盖整个 span。
        # 原门槛只看 merged[1] 或 len(items)>=NCHUNK，会把这种「纯外部段覆盖」误杀，
        # 导致 11 个 link 永远不投 sketch、父节点卡 Open。放行条件补上「merged[0] 含外部段」，
        # 后续 check_chain 仍做连续覆盖自检，不通过则不会提交。
        if merged and (merged[1] or len(items) >= NCHUNK or any(x.get('ext') for x in merged[0])):
            items = merged[0]
            log('sketch %s 吸收外部已 Proved link 段：%d 段中 %d 段为外部节点，替代 %d 个 chunk'
                % (label, len(items), sum(1 for x in items if x.get('ext')), len(merged[1])))
        elif len(items) < NCHUNK or sum(int(it.get('nb') or CHUNK) for it in items) != span:
            done[label] = 'pieces=%d' % len(items)
            # 件数不够就静默跳过，是「link 永远收不了口」的头号成因
            # （2026-12-27 grp14 s07：ids 少一条 1665 -> 只凑齐 249/250 ->
            #  sketch 从未提交、children 恒为 0，而日志里看不出任何异常）。
            # 现在明确报出缺哪几个 k。
            have = set()
            for it in items:
                m2 = re.match(r'^(\d+)', str(it.get('k') or ''))
                if m2:
                    have.add(int(m2.group(1)))
            miss = [k for k in range(first_k, first_k + NCHUNK) if k not in have]
            log('sketch %s：chunk 件数不足（%d/%d），本轮不投 sketch；缺 %d 个：%s'
                % (label, len(items), NCHUNK, len(miss),
                   ', '.join('k%04d' % k for k in miss[:30])))
            try:
                kids = active_children(tid)
            except Exception:
                kids = []
            if not kids:
                log('sketch %s：link 树上 0 个 chunk children 且无 sketch 提交 -> 该 link 永远收不了口，先补齐上面缺的 chunk' % label)
            continue
        # 提交前自检：块区间链必须连续覆盖本 link，否则线上 omega 必 CE —— 不投。
        bad = check_chain(items, b0)
        if bad:
            done[label] = 'bad_chain'
            log('sketch %s 的块区间链不连续（%s）—— 不提交，避免平台 CE' % (label, bad))
            continue
        # 叶子不等：平台的 sketch 可以先投、挂着 PENDING，等叶子证完再自动收口。
        # 2026-12-23 用户决定：link 的 sketch 一早就跟叶子证明一起交，
        # 不再等「所有 chunk 都 Proved」——否则最后几个 link 会一直拖住整条链。
        sts = chunk_status(items)
        # 收口体检：生效 entry 的孩子都证完了，link 却还是 Open ——
        # 说明分解树里还挂着别的义务（多半是旧 sketch 的 children 没撤干净）。
        if items and all(sts.get(it['k']) == 'Proved' for it in items):
            log('sketch %s：孩子全证完但 link 仍 Open —— 检查分解树是否还挂着旧 sketch 的 children'
                % label)
        # ---- import 清单比对（优先「无 b 节点」之后清单会变）----
        # 同一区间的平行节点换了以后，这个 link 想 import 的节点也就换了；已接受的
        # 老 sketch 必须换成新的，否则分解树里两套 children 并存，link 永远收不了口。
        # 换法：先投新的，等新的被接受后下一轮再撤老的 —— 中间不留「老的新都没生效」的窗口。
        want = desired_imports(items)
        if acc:
            # 当前生效的是**最新**那份（提交列表按新到旧排；分解树里
            # 未 deprecated 的最新 entry 就是它，派工也跟着它走）。
            keep = acc[0]
            kcontent = fetch_solution(keep.get('id'))
            if not kcontent:
                done[label] = 'unknown'
                log('sketch %s：读不到已接受 sketch 的原内容，本轮不动（等下一轮重试）' % label)
                continue
            kimports = sketch_imports(kcontent)
            # 更旧的已接受 sketch：在分解树里挂着的 children 不该再算义务 -> 撤掉。
            for x in acc[1:]:
                try:
                    patch('/submissions/%s' % x.get('id'), {'deprecated': True})
                    log('sketch %s：撤掉更旧的 sketch %s（保留最新 %s）'
                        % (label, x.get('id'), keep.get('id')))
                except Exception as e:
                    log('sketch %s 撤旧失败 %r' % (label, repr(e)[:100]))
            # 退役被弃用的重复副本（同一区间的 b 变体）：每轮有上限，分几轮做完。
            # 保留清单 = 当前生效那份的 import（不是 want：want 会随节点被证完而漂移）。
            for x in acc_all:
                if x.get('id') == keep.get('id'):
                    continue
                try:
                    nret = retire_abandoned(x.get('id'), kimports, tid)
                    if nret:
                        log('sketch %s：退役 %d 个被弃用的重复副本节点' % (label, nret))
                except Exception as e:
                    log('sketch %s 退役失败 %r' % (label, repr(e)[:100]))
            if need_plain_upgrade(kimports, want, items):
                # 当前这份还在用 b 变体、目标清单该用无 b 的那个 -> 换一份新的
                log('sketch %s：import 清单过时（优先无 b 节点），换新 sketch' % label)
            else:
                done[label] = 'accepted'
                continue
        elif pend:
            # 没有已接受的 sketch，但有一份还在 PENDING：等它落地，别再投一份。
            done[label] = 'pending'
            continue
        npd = sum(1 for it in items if sts.get(it['k']) == 'Proved')
        if npd < len(items):
            log('sketch %s 提前投（叶子 %d/%d 已证，其余交给平台等）'
                % (label, npd, len(items)))
        sketch = os.path.join(WD, 'p2m_sketch_%s_%s.lean' % (GRP, label))
        L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
        # 若某 chunk 由别的（平行）节点证过，import 并调用那个已证的节点。
        # 例如 grp20_k1943 仍是 Open，但 grp20_v2_k1943 已 Proved 且覆盖同一区间，
        # 直接调用 v2 版本即可，不必重复证明。
        for it in items:
            use = it.get('proved_by') or it['name']
            # 复用他人节点时，检索口径给的是短名（无命名空间），
            # 平台模块名却是 Theorems.Thm_<完整名去点>，这里补回命名空间。
            if '.' not in use:
                use = 'Richstein2001.' + use
            it['use_name'] = use
            L.append('import Theorems.Thm_' + use.replace('.', '_'))
        L += ['', 'set_option maxRecDepth 200000',
              'theorem solution (b : Nat) (hb : b < 400000001)',
              '    (hlo : %d <= b) (hhi : b < %d) :' % (b0, b0 + NCHUNK * CHUNK),
              '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))',
              '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->',
              '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\',
              '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)',
              '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\',
              '          n = p + q := by']
        # 派发形状：平衡二叉（扁平 by_cases 链在 250 chunk 时平台 CE，见 balanced_lines）。
        # 名字必须与 chunk 定理名逐字一致（grp19_k1851，不是 grp19_1851）；
        # 若该区间由平行节点证过，则调用那个已证的节点（use_name）。
        L += balanced_lines(items)
        content = chr(10).join(L) + chr(10)
        open(sketch, 'w', encoding='utf-8').write(content)
        # 内容指纹写进 explanation：下一轮若上次是 CE 且指纹相同，说明内容没改过，
        # 再投一次还是同样的 CE —— 别拿平台当调试器刷。
        # 2026-12-23: grp04 s16 正是因为读错拆块表、每轮都投同一份坏内容，连吃 10 个 CE。
        import hashlib
        sha = hashlib.sha256(content.encode('utf-8')).hexdigest()[:8]
        last = subs[0] if subs else None
        if last and last.get('status') == 'CE' and ('[sha256:%s]' % sha) in (last.get('explanation') or ''):
            done[label] = 'ce_same'
            log('sketch %s 内容未变（sha %s）且上次判 CE，不重投' % (label, sha))
            continue
        try:
            r = submit_sketch(tid, sketch, b0, label, sha)
            log('sketch %s -> %s (sha %s)' % (label, r, sha))
        except Exception as e:
            log('sketch %s failed: %s' % (label, repr(e)[:120]))
        done[label] = 'submitted'
    return done


def submit_sketch(tid, path, b0, label, sha=''):
    import uuid
    bnd = '----wb' + uuid.uuid4().hex
    expl = ('Reduction sketch for %s link %s (blocks %d-%d): import the %d chunk theorems '
            'and dispatch b to the unique chunk covering it by nested by_cases; each chunk '
            'is a %d-block direct certificate closed by RSFrame.block_of_cov.'
            % (GRP, label, b0, b0 + NCHUNK * CHUNK, NCHUNK, CHUNK))
    if sha:
        expl += ' [sha256:%s]' % sha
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
        'https://prove2.me/api/v1/verify', data=b''.join(body), method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
                 'Content-Type': 'multipart/form-data; boundary=' + bnd})
    r = json.loads(urllib.request.urlopen(req, timeout=180).read())
    return r.get('status') or r.get('submission_id')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max', type=int, default=60)
    ap.add_argument('--no-sketch', action='store_true')
    ap.add_argument('--sketch-only', action='store_true')
    ap.add_argument('--parent-tid', default=None,
                    help='父节点 tid；提供则做分解树交叉校验，父节点已 Proved 时不派工')
    a = ap.parse_args()

    ids = {}
    try:
        ids.update(json.load(open(IDS)))
    except Exception:
        pass
    ids = collect_ids(ids)
    json.dump(ids, open(IDS, 'w'), indent=1)
    log('ids: %d' % len(ids))

    # 区块级索引：把「哪些区块已经被证过」落盘，供 dispatch 与 chunk job 复用。
    # 用**区间标题检索**（p2m_block_search）建立 —— 只有这样才能发现父节点
    # 分解树之外的平行节点（grp20_v2_* 之类），否则会把对方已证的区块
    # 误判成待证而重复证明。
    zone_base = GRPBASE
    zone_count = int(os.environ.get('P2M_ZONE_COUNT', '0') or 0)
    if zone_count:
        try:
            import p2m_block_search as BS
            # 增量刷新：只重扫「未证」与「新增」的区间，已证区间沿用缓存。
            # 全量重扫 2000 区间要 5 分钟以上，每轮 sweep 都全扫太慢。
            if os.environ.get('P2M_SKIP_INDEX_REFRESH', '') == '1':
                # 该战区没有别的会话在证（没有平行节点），区间标题检索纯属浪费
                # —— 实测每轮 ~191s，而本轮状态表已经覆盖全部 chunk。
                log('按配置跳过区块索引刷新（本战区无并行节点）')
            else:
                bidx, bstat = BS.refresh(GRP, zone_base, zone_count, CHUNK, 8,
                                         os.environ.get('P2M_BLOCK_INDEX', 'block_index.json'))
                log('block index: %d 区间，%d 已证（本轮重扫 %d）'
                    % (bstat['total'], bstat['proved'], bstat['rescanned']))
            # 交叉校验：检索口径与分解树口径不一致时告警。
            # 2026-12-18 教训：检索口径曾把已完全收官的 grp11 战区误判成「平台空白」，
            # 导致差点重建 2080 个已存在的节点。分解树是权威来源。
            try:
                import p2m_zone_tree_scan as ZTS
                ptid = a.parent_tid or os.environ.get('P2M_PARENT_TID', '')
                if ptid:
                    tr = ZTS.scan(ptid, workers=8)
                    log('tree cross-check: parent=%s links=%d chunk %d/%d'
                        % (tr['parent_status'], tr['links_total'],
                           tr['chunks_proved'], tr['chunks_total']))
                    # 收官判据：**父节点 Proved 即战区收官**。
                    # 父归约一旦被平台接受，这一段区块的归约就认定为完成；
                    # 再逐个去证剩下的 chunk/link 属于重复劳动
                    # （用户 2026-12-18 定的规则：父 Proved = 战区做完）。
                    if tr['parent_status'] == 'Proved':
                        log('父节点已 Proved —— 战区已收官，停止派工')
                        a.no_dispatch = True
            except Exception as e:
                log('tree cross-check skipped: %r' % repr(e)[:120])
        except Exception as e:
            log('block index failed: %r' % (e,))

    try:
        links = json.load(open(LINKS))
    except Exception:
        links = {}
    # 战区已收官（父节点 Proved）时不做任何证明动作：既不派 chunk，也不补 sketch。
    if links and not a.no_sketch and not getattr(a, 'no_dispatch', False):
        try:
            sketch_missing(links, ids)
        except Exception as e:
            log('sketch pass failed:', repr(e)[:160])

    # 把本轮算好的 chunk 状态表写盘，给同轮的 dispatch 复用：
    # 同一轮里不必把 2000 个 chunk 的状态查两遍（实测每遍 ~200s）。
    sfile = os.environ.get('P2M_STATUS_FILE', '').strip()
    if sfile and STATUS_CACHE:
        try:
            d = os.path.dirname(sfile)
            if d:
                os.makedirs(d, exist_ok=True)
            json.dump(STATUS_CACHE, open(sfile, 'w'), ensure_ascii=False)
            log('状态表已写出 %d 条 -> %s' % (len(STATUS_CACHE), sfile))
        except Exception as e:
            log('状态表写盘失败:', repr(e)[:120])

    if a.sketch_only:
        return

    # 分解树交叉校验判定战区已收官 -> 不再派工（省平台核验额度）。
    if getattr(a, 'no_dispatch', False):
        log('战区已收官（父节点 Proved），本轮不派工')
        json.dump({'matrix': [], 'plan': {}}, open(OUT, 'w'), indent=1)
        print(json.dumps([]))
        return

    plan = {}
    try:
        plan = json.load(open(PLAN))
    except Exception:
        pass
    busy = busy_chunks()
    log('busy chunks: %d' % len(busy))

    from concurrent.futures import ThreadPoolExecutor
    todo = []
    cand = []
    for k, tid in ids.items():
        pk = '%s_k%s' % (GRP, k)
        if k in busy:
            continue
        cand.append((pk, k, tid))
    def q(item):
        pk, k, tid = item
        try:
            return pk, k, tid, g('/theorems/' + tid).get('status')
        except Exception:
            return pk, k, tid, None
    try:
        ext_segs = sorted(external_proved_segments(), key=lambda x: x[0])
    except Exception:
        ext_segs = []
    n_abs_skip = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        for pk, k, tid, st in ex.map(q, cand):
            n = int(k.rstrip('b'))
            b0c = GRPBASE + (n - 1) * CHUNK
            if st == 'Open' and ext_segs and covered_by_external(b0c, CHUNK, ext_segs):
                n_abs_skip += 1
                continue
            if st == 'Open':
                n = int(k.rstrip('b'))
                todo.append({'key': pk, 'tid': tid, 'b0': GRPBASE + (n - 1) * CHUNK})
            elif st is None:
                n = int(k.rstrip('b'))
                todo.append({'key': pk, 'tid': tid, 'b0': GRPBASE + (n - 1) * CHUNK})
    if n_abs_skip:
        log('吸收外部已 Proved link：跳过 %d 个已被其区间完整覆盖的 chunk 派工' % n_abs_skip)
    todo.sort(key=lambda x: x['key'])
    todo = todo[:a.max]
    log('todo: %d' % len(todo))
    json.dump({'matrix': todo, 'plan': {t['key']: {'tid': t['tid'], 'b0': t['b0']} for t in todo}},
              open(OUT, 'w'), indent=1)
    print(json.dumps(todo))


if __name__ == '__main__':
    main()
