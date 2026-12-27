#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grp17 战区调度器：按「平台在飞数量」限流取任务，生成动态矩阵。

要点：
  * chunk 状态不逐个查平台：用 36 个 link 的 decompositions 一次拿到 900 个子节点状态（36 次请求）
  * 在飞/失败次数从平台最近提交列表里统计（一次请求）
  * todo = Open 且无在飞提交 且历史失败次数 < 3；数量受 --cap 限制（cap - 在飞数）
输出 plan_run.json = {matrix: [{key, tid, b0}], plan: {...}}
"""
import argparse, json, os, re, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, active_entry

IDS = os.path.join(WD, os.environ.get('P2M_IDS_FILE', 'all_grp17_ids.json'))
PLAN = os.path.join(WD, os.environ.get('P2M_PLAN_FILE', 'chunk_plan_grp17.json'))
LINKS = os.path.join(WD, os.environ.get('P2M_LINKS_FILE', 'open_links_grp17.json'))
OUT = os.path.join(WD, 'plan_run.json')
GRP = os.environ.get('P2M_GRP', 'grp17')
PART = os.environ.get('P2M_PART', 'part_3')
GRPBASE = int(os.environ.get('P2M_GRPBASE', '52640000'))
CHUNK = int(os.environ.get('P2M_CHUNK', '20'))
# 每 link 的 chunk 数：兼容模式（见 p2m_p8_struct.py）—— 优先用 p8_struct_<grp>.json，
# 其次环境变量，最后平台探测。chunk -> link 的映射依赖它，结构错了会派错活。
import p2m_p8_struct as _pstruct
_STRUCT = _pstruct.resolve(GRP, GRPBASE, part=PART, chunk=CHUNK)
NCHUNK = int(_STRUCT['nchunk'])
NLINK = int(_STRUCT['nlink'])
LINK_BLOCKS = int(_STRUCT['link_blocks'])
# 放弃阈值：只对**实质**失败生效（平台侧的瞬时错误不算，见 TRANSIENT_MARKS）。
# 2026-12-23: 原值 3 太紧 —— 一个 chunk 被 guard 的词法超时连撞 3 次就会被 CI 永久放弃，
# 只能等别的会话手工重投。放宽到 5。
MAX_TRY = int(os.environ.get('P2M_MAX_TRY', '5'))
# 认领表 TTL（秒）：默认 600。
# 认领的目的是**别让两个 worker 同时证同一个 chunk**，而不是「占住不放」。
# 原值 1800 会把「投过一次就失败」的 chunk 压住 30 分钟：失败发生在提交后 ~100 s，
# 而认领要等 30 分钟才过期，失败块要等 3 轮 sweep（约 25 分钟）才重派（grp03 k0140 实测）。
# GH 的 chunk job 最长 ~240 s，600 s 仍留足余量。
CLAIM_TTL = int(os.environ.get('P2M_CLAIM_TTL', '600'))
# 拆块任务：出洞的 20 块 chunk 被拆成两个 10 块子节点（split_chunks_grp04.json）。
# 半块用宽池模板 ext4（素数池 77383#、fOK 上限 5988285455），
# 因为 ext4 的 PR 字面量比 ext2 大 12.7 KB，20 块塞不进 1 MB 上限。
SPLIT = os.path.join(WD, os.environ.get('P2M_SPLIT_FILE', 'split_chunks_%s.json' % GRP))
SPLIT_FOK = os.environ.get('P2M_SPLIT_FOK', '5988283455')   # = 77384^2 - 1（ext4 模板的真实上限）
SPLIT_EMIT = os.environ.get('P2M_SPLIT_EMIT', 'emit_cover20_tight_ext4.py')
# 宽池映射（2026-12-19）：出洞的 20 块 chunk 走「宽池模板 + 平台 Definition 导入」。
#   key = plan key（如 grp05_k1066b），value = {nb, fok, emit, import_fw}
# 为什么需要 import_fw：ext4/ext5/ext6 的 PR 字面量比 ext2 大 13~16 KB，
# 框架再内联 ~54 KB，20 块证明体会超平台 1 MB 上限；
# 把框架发布成 Definition、证明体只留 import Definitions.Def_xxx + RSData 参数，
# 省 50+ KB，20 块宽池才塞得进去（grp16 上已验收 ACCEPTED）。
WIDE = os.path.join(WD, os.environ.get('P2M_WIDE_MAP', 'wide_map_%s.json' % GRP))


def log(*a):
    print('[sweep %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def load_split_registry():
    """读拆块登记表：按 part 优先取文件，且每条都用 b0 对账。

    2026-12-25 修（part_11/grp05）：原来只读 split_chunks_<grp>.json 且**不校验 b0**，
    于是别的 part 留下的旧登记表会把本战区**同号** chunk 误判成「已拆成半节点」
    而永远跳过派工。实测：part_3 留下的 split_chunks_grp05.json（b0 5216xxxx）
    里有 14/82/504/592/684/720，正好是 part_11 grp05 里 6 个出洞块（b0 6016xxxx）
    —— 这 6 块一条工都没派过，link 永远收不了口。
    现在：优先 split_chunks_<grp>p<part#>.json，再退回旧名；每条按 b0 对账，
    对不上（别的 part 的残留）一律忽略。
    """
    pt = PART.replace('part_', 'p')
    cands = []
    if os.environ.get('P2M_SPLIT_FILE'):
        cands.append(os.environ['P2M_SPLIT_FILE'])
    cands.append('split_chunks_%s%s.json' % (GRP, pt))
    cands.append('split_chunks_%s.json' % GRP)
    for nm in cands:
        p = os.path.join(WD, nm)
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if not d:
            continue
        good = {}
        for k, ent in d.items():
            try:
                n = int(str(k).rstrip('b'))
            except Exception:
                continue
            want = GRPBASE + (n - 1) * CHUNK
            try:
                got = int(ent.get('b0') or 0)
            except Exception:
                got = 0
            if got != want:
                log('split 表 %s 的 k%s b0=%d 与本战区应有 %d 不符（别的 part 的残留），忽略'
                    % (nm, k, got, want))
                continue
            good[str(k)] = ent
        if good:
            log('split 表: %s（有效 %d / 共 %d 条）' % (nm, len(good), len(d)))
            return good
    return {}


def chunk_statuses(links, ids):
    """用 link 的 decomposition 拿 chunk 的状态与 theorem_id（少请求）。

    分解树是比 publish-jobs 稳得多的来源：publish-jobs 只保留最近若干条，
    一次建 400 个节点就会把旧的挤出窗口；而分解树永远给出当前的全部子节点。
    这里顺带把 theorem_id 回填进 ids，让 ids 文件能从空自愈。

    **以树为准（2026-12-24 用户要求「有无 b 节点优先吸收或证明」的落地方式）：**
    link 的义务 = 平台分解树上挂着的子节点。平台文档：「父节点在被 import 的子节点
    全部 Proved 后自动 Proved」——所以树上挂几个就得证几个，少证一个 link 收不了口。

    因此派工只认树上的节点：
      * 树上同时挂着 plain 和 b 两个变体（换 sketch 的过渡窗口）——两个都要证；
      * 树上是 b、而登记表里还留着同区间的 plain ——把 plain 从登记表里删掉，
        否则会重复派工（同一区间证两遍，白吃核验额度）。

    「优先无 b」不在这里做，而是在 **sketch 的 import 清单**里做
    （见 p2m_sweep.prefer_plain_chunks）：换掉 sketch 之后，平台树上的
    子节点自然就变成 plain 节点，这边跟着树走即可。
    """
    st = {}
    for label, tid in sorted(links.items()):
        try:
            _sid, kids = active_entry(tid)
        except Exception:
            continue
        # 按 chunk 序号归组：同一区间的多个变体（plain / b）都算树上的义务
        byn = {}
        for x in kids:
            nm = x.get('theorem_name') or ''
            m = re.search(r'_k(\d+[a-z]?)$', nm)
            if not m:
                continue
            key = m.group(1)
            dig = key.rstrip('b')
            if not dig.isdigit():
                continue
            n = int(dig)
            if not x.get('theorem_id'):
                continue
            byn.setdefault(n, {})[key] = x
        for n, variants in byn.items():
            for key, x in variants.items():
                st[key] = x.get('status')
                ids[key] = x.get('theorem_id')
            # 同区间的其它变体不在树上 -> 从登记表里去掉（否则会重复派工）
            for cand in ('%04d' % n, '%04db' % n, str(n), str(n) + 'b'):
                if cand not in variants:
                    ids.pop(cand, None)
    return st


# 平台侧的**瞬时**失败：不是证明本身的问题，重投同一个内容通常就过了。
# 2026-12-23 实测过两类：
#   'Could not enqueue the submission: could not store the proof file: <none>. Retry unchanged.'
#   'Submission rejected by the soundness guard: could not lex the submitted code:
#    Token scanner timed out after 30.0s'  （900 KB 证明体，平台端词法扫描超时）
# 这类失败**不能**计入放弃阈值，否则一个本来没问题的 chunk 会被 CI 永久放弃。
TRANSIENT_MARKS = (
    'could not enqueue', 'could not store the proof file',
    'token scanner timed out', 'retry unchanged',
    'rate limit', 'too many requests', 'service unavailable',
    'temporarily unavailable', 'internal server error',
)


def is_transient(msg):
    m = (msg or '').lower()
    return any(x.lower() in m for x in TRANSIENT_MARKS)


def release_failed_claims(claims, ids, failed_tids):
    """失败块的认领立刻释放。

    认领的目的是「别让两个 worker 同时证同一个 chunk」。一旦那次提交已经
    失败（平台侧 300s 编译超时 / 30s 词法超时都是这类），持有者已经收工，
    认领没有再保护任何东西；按 TTL 压着只会让失败块空转排队。
    part_6 grp25 实测：失败块要等 ~30 分钟才被重派，而失败占提交量约 20%。

    返回 (剩余认领, 被释放的认领 key)。
    """
    pfx = GRP + '_k'
    keep, released = {}, []
    for k, v in (claims or {}).items():
        ik = k[len(pfx):] if k.startswith(pfx) else k
        tid = (ids or {}).get(ik)
        if tid and tid in failed_tids:
            released.append(k)
            continue
        keep[k] = v
    return keep, released


def submission_stats(pages=6):
    """平台最近提交：每个 theorem 的最新状态、失败次数、失败分类。

    返回 (latest, fails, failed_tids)：
      latest      —— 最近一页里每个 theorem 最新一次提交的状态（算「在飞」用）
      fails       —— **实质**失败次数（瞬时平台错误不计入，避免误放弃）
      failed_tids —— 最新一次提交是失败/拒绝的 theorem（优先重派 + 释放认领）

    为什么要翻多页：平台 /submissions 单页上限就是 100 条（limit=300 也只回 100），
    按本舰队 ~170 条/小时的提交速率，一页只覆盖 ~15 分钟；只看一页的话失败块
    很快就滑出窗口，「失败块优先重派」形同虚设 —— 实测 part_6 grp25 的失败块
    要等认领过期（~30 分钟）才被重派，白白空转。因此这里翻 pages 页收集失败信息，
    但「在飞」仍只按第一页算，避免改变每轮派工额度。
    """
    latest, fails, failed_tids = {}, {}, set()
    seen = set()
    try:
        n = max(1, int(pages))
    except Exception:
        n = 1
    for page in range(1, n + 1):
        try:
            path = '/submissions?limit=100' if page == 1 else '/submissions?limit=100&page=%d' % page
            r = g(path)
        except Exception:
            break
        subs = r.get('submissions') or []
        if not subs:
            break
        for s in subs:
            tid = s.get('theorem_id')
            if not tid:
                continue
            stt = s.get('status')
            # 列表按新到旧排（页间也是新→旧）：同一 tid 只认第一条（最新那条）。
            # 旧写法后面又用 later 条目覆盖，结果「最新状态」其实变成了最旧那条。
            first = tid not in seen
            if first:
                seen.add(tid)
                if page == 1:
                    latest[tid] = stt
            if stt in ('CE', 'SORRY', 'REJECTED', 'ERROR', 'FAILED'):
                if first and not is_transient(s.get('error_message')):
                    fails[tid] = fails.get(tid, 0) + 1
                if first:
                    failed_tids.add(tid)
    return latest, fails, failed_tids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cap', type=int, default=10, help='平台在飞上限（本次最多再投多少）')
    ap.add_argument('--max', type=int, default=20)
    ap.add_argument('--no-claim', action='store_true')
    ap.add_argument('--github-output', action='store_true',
                    help='把 matrix 写进 $GITHUB_OUTPUT（动态矩阵用）')
    a = ap.parse_args()

    ids = json.load(open(IDS)) if os.path.exists(IDS) else {}
    links = json.load(open(LINKS)) if os.path.exists(LINKS) else {}
    log('ids=%d links=%d' % (len(ids), len(links)))

    # 战区收官判据：**父节点 Proved 即该战区做完**（用户 2026-12-18 定的规则）。
    # 父节点已 Proved 就不再派任何 chunk —— 继续派是重复劳动。
    ptid = os.environ.get('P2M_PARENT_TID', '').strip()
    if ptid:
        try:
            if g('/theorems/%s' % ptid).get('status') == 'Proved':
                log('父节点 %s 已 Proved —— 战区收官，本轮不派工' % ptid)
                json.dump({'matrix': [], 'plan': {}}, open(OUT, 'w'), indent=1)
                if a.github_output:
                    gout = os.environ.get('GITHUB_OUTPUT')
                    if gout:
                        with open(gout, 'a', encoding='utf-8') as f:
                            f.write('matrix=[]' + chr(10))
                print(json.dumps([]))
                return 0
        except Exception as e:
            log('父节点状态查询失败 %r' % (e,))

    st_map = chunk_statuses(links, ids)
    log('link decomposition 覆盖到 %d 个 chunk' % len(st_map))
    # 回写 ids：分解树是权威来源，publish-jobs 只是补充
    try:
        json.dump(ids, open(IDS, 'w'), indent=1, sort_keys=True)
        log('ids 回写 %d 条' % len(ids))
    except Exception as e:
        log('ids 回写失败: %r' % repr(e)[:100])
    latest, fails, failed_tids = submission_stats()
    mine = set(ids.values())
    inflight = set(t for t, s in latest.items() if s == 'PENDING' and t in mine)
    log('我的 chunk 在飞 %d 个（平台全局 PENDING %d）'
        % (len(inflight), sum(1 for s in latest.values() if s == 'PENDING')))

    # 没被 decomposition 覆盖到的 chunk，单独查一次状态（通常很少）
    # 复用 sweep 阶段算好的状态表：同一轮里不必把 2000 个 chunk 状态查两遍
    # （实测每遍 ~200s，是 sweep 步骤耗时的最大头）
    sfile = os.environ.get('P2M_STATUS_FILE', '').strip()
    if sfile and os.path.exists(sfile):
        try:
            pre = json.load(open(sfile))
            add = 0
            for k, s in pre.items():
                if s and k not in st_map:
                    st_map[k] = s
                    add += 1
            log('复用 sweep 状态表 %d 条（表内共 %d 条）' % (add, len(pre)))
        except Exception as e:
            log('状态表复用失败: %r' % repr(e)[:120])

    # 已证缓存：已 Proved 的 chunk 不必每次重查（400 次请求要一分钟多，
    # 而字典序取样会漏掉新建的 chunk —— 必须按缓存增量查）。
    cache_path = os.path.join(WD, os.environ.get('P2M_PROVED_CACHE',
                                                 'proved_cache_%s.json' % GRP))
    cache = {}
    try:
        cache = json.load(open(cache_path))
    except Exception:
        cache = {}
    # 本轮已知 Proved 的 chunk 直接入缓存，下轮就不必再查它
    for k, s in list(st_map.items()):
        if s == 'Proved':
            cache[k] = True
    missing = [k for k in ids if k not in st_map and k not in cache]
    if missing:
        from concurrent.futures import ThreadPoolExecutor
        def q(k):
            try:
                return k, g('/theorems/' + ids[k]).get('status')
            except Exception:
                return k, None
        with ThreadPoolExecutor(max_workers=10) as ex:
            for k, s in ex.map(q, missing):
                st_map[k] = s
                if s == 'Proved':
                    cache[k] = True
        log('补查 %d 个 chunk 状态' % len(missing))
    for k in cache:
        st_map.setdefault(k, 'Proved')
    try:
        json.dump(cache, open(cache_path, 'w'), indent=1, sort_keys=True)
    except Exception as e:
        log('缓存写入失败: %r' % repr(e)[:80])
    log('已证缓存 %d 条，本轮补查 %d 条' % (len(cache), len(missing)))

    # 跨会话避让：别的 worker（如本地工人）把认领写进仓库
    claimed = {}
    cpath = os.path.join(WD, os.environ.get('P2M_CLAIMS_FILE', 'local_claims_grp17.json'))
    if os.path.exists(cpath):
        try:
            claimed = json.load(open(cpath))
        except Exception:
            claimed = {}
    now = time.time()
    claimed = {k: v for k, v in claimed.items() if now - float(v.get('at', 0)) < CLAIM_TTL}
    claimed, released = release_failed_claims(claimed, ids, failed_tids)
    if released:
        log('释放失败块的认领 %d 个：%s' % (len(released), sorted(released)[:10]))
    if claimed:
        log('避让中（别的 worker 认领）：%s' % sorted(claimed))

    # 拆块登记（出洞的 chunk -> 两个 10 块半节点）
    split_reg = load_split_registry()
    if not split_reg:
        log('拆块登记为空或读不到：%s' % SPLIT)
    split_chunks = set(int(x) for x in split_reg.keys() if str(x).isdigit())
    # 宽池映射（出洞的 20 块 chunk -> nb/fok/emit/import_fw）。
    # 必须在「回写 plan」之前加载，否则 L220 的 wide_reg.get() 会
    # UnboundLocalError（Python 把它当局部变量，赋值却在其后）。
    try:
        wide_reg = json.load(open(WIDE, encoding='utf-8')) if os.path.exists(WIDE) else {}
    except Exception:
        wide_reg = {}
    if wide_reg:
        log('宽池映射 %d 个 chunk: %s' % (len(wide_reg), ', '.join(sorted(wide_reg))))

    # 回写 plan：pipeline 用 plan[KEY] 取 tid/b0，必须是最新的
    try:
        cur = json.load(open(PLAN)) if os.path.exists(PLAN) else {}
    except Exception:
        cur = {}
    # 登记表里已淘汰的变体（换了 sketch 之后 b 副本不再上树）要从 plan 里清掉，
    # 否则 plan 里会同时留着 plain 和 b 两个 key，pipeline 取到哪个全靠运气。
    _dead = []
    for _pk in list(cur):
        _m = re.match(r'^%s_k(\d+[a-z]?)$' % re.escape(GRP), _pk)
        if _m and _m.group(1) not in ids:
            _dead.append(_pk)
    for _pk in _dead:
        cur.pop(_pk, None)
    if _dead:
        log('plan 清理：移除 %d 个已不在登记表里的旧 key' % len(_dead))
    for k, tid in ids.items():
        try:
            n = int(k.rstrip('b'))
        except Exception:
            continue
        _key = '%s_k%s' % (GRP, k)
        cur[_key] = {'tid': tid, 'b0': GRPBASE + (n - 1) * CHUNK,
                     'link': 's%02d' % ((n - 1) // NCHUNK + 1)}
        _wm = wide_reg.get(_key) or {}
        if _wm:
            cur[_key].update({'nb': int(_wm.get('nb') or CHUNK),
                              'fok': str(_wm.get('fok') or ''),
                              'emit': _wm.get('emit') or '',
                              'import_fw': _wm.get('import_fw') or ''})
    json.dump(cur, open(PLAN, 'w'), indent=1, sort_keys=True)
    log('plan refreshed: %d entries' % len(cur))

    todo = []
    # 区块级守卫：同区间的兄弟节点可能已 Proved（例如 grp20_v2_* 变体）。
    # 派发前先查区块索引，已证区块一律不派 —— 重复证明白占平台核验额度。
    # 区块级守卫：按**区间标题检索**建立的索引（p2m_block_search）。
    # 同一段区块可能已有别的（平行）节点被证过，派发前先核对，避免重复证明。
    guard_idx = {}
    try:
        import p2m_block_search as BS
        guard_idx = BS.load(os.environ.get('P2M_BLOCK_INDEX', 'block_index.json'))
        log('block guard: %d 个区间索引载入' % len(guard_idx))
    except Exception as e:
        log('block guard unavailable: %r' % (e,))
    # 外部已 Proved link 段（别人已证的区间）：这些 chunk 由我们 link 的 sketch 直接引用
    # 外部 link 定理覆盖，不再派工重复证明。与 p2m_sweep 的 sketch 合并共用同一缓存。
    try:
        import p2m_ext_links as EXT
        ext_segs = sorted(EXT.external_proved_segments(
            g, GRP, PART, GRPBASE, NLINK, LINK_BLOCKS, CHUNK,
            parent_tid=os.environ.get('P2M_PARENT_TID', '').strip()), key=lambda x: x[0])
    except Exception as e:
        log('ext segments unavailable: %r' % (repr(e)[:100],))
        ext_segs = []
    n_ext_cov = 0
    for k, tid in ids.items():
        st = st_map.get(k)
        if st != 'Open':
            continue
        if ext_segs:
            n0c = int(k.rstrip('b'))
            if EXT.covered_by_external(GRPBASE + (n0c - 1) * CHUNK, CHUNK, ext_segs):
                n_ext_cov += 1
                continue
        # 已被拆成半节点的 chunk：原来的 20 块节点永远过不了覆盖洞，
        # 它的证明由两个 10 块半节点承担，别再派它（每轮白跑一个 job）。
        try:
            if int(k.rstrip('b')) in split_chunks:
                continue
        except Exception:
            pass
        if guard_idx:
            try:
                n0 = int(k.rstrip('b'))
            except ValueError:
                n0 = 0
            if n0:
                blo = GRPBASE + (n0 - 1) * CHUNK
                covered, cname = BS.covered_by_proved(guard_idx, blo, CHUNK)
                if covered:
                    log('%s 区块 [%d,%d) 已由 %s 证过，跳过派发' % (k, blo, blo + CHUNK, cname))
                    continue
        if tid in inflight:
            continue
        if ('%s_k%s' % (GRP, k)) in claimed:
            continue
        _key = '%s_k%s' % (GRP, k)
        _wm = wide_reg.get(_key) or {}
        # 宽池重试：之前用窄池失败的那几次不算数（失败原因已经变了）
        if fails.get(tid, 0) >= MAX_TRY and not _wm:
            log('%s 已失败 %d 次，放弃' % (k, fails[tid]))
            continue
        n = int(k.rstrip('b'))
        _item = {'key': _key, 'tid': tid, 'b0': GRPBASE + (n - 1) * CHUNK,
                 # prio=0：上一次提交失败过 —— 优先重派（它们最容易拖住战区收口）
                 'prio': 0 if tid in failed_tids else 1}
        if _wm:
            _item.update({'nb': int(_wm.get('nb') or CHUNK),
                          'fok': str(_wm.get('fok') or ''),
                          'emit': _wm.get('emit') or '',
                          'import_fw': _wm.get('import_fw') or ''})
            log('%s 走宽池：%s fok=%s import=%s'
                % (_key, _item['emit'], _item['fok'], _item['import_fw'] or '-'))
        todo.append(_item)

    if n_ext_cov:
        log('吸收外部已 Proved link：%d 个 chunk 区间已被外部已证段覆盖，本轮不派工' % n_ext_cov)

    # ---- 拆块任务（10 块半节点）：出洞的 chunk 走这条路
    # 原来的 20 块节点在宽池下装不下（1 MB 上限），拆成两个 10 块节点后
    # 用 ext4 宽池模板就能把洞补上。
    try:
        split = split_reg
    except Exception:
        split = {}
    if split:
        log('拆块登记 %d 个 chunk' % len(split))
        for k in sorted(split, key=lambda x: int(x)):
            entry = split[k]
            # plain 节点自己已经证过了（直证重试成功、或 wrapper 已经收口）
            # -> 两个半节点不用再派，省掉白跑的 10 块作业。
            try:
                _pk = '%s_k%04d' % (GRP, int(k))
                _ptid = (cur.get(_pk) or {}).get('tid')
                if _ptid and g('/theorems/%s' % _ptid).get('status') == 'Proved':
                    log('%s 的 plain 节点已 Proved -> 半节点不再派工' % _pk)
                    continue
            except Exception:
                pass
            for i, h in enumerate(entry.get('halves') or []):
                htid = h.get('tid')
                if not htid:
                    continue
                # plan key 统一零填充（grp05_k0014b_h1），与 auto_split 写 plan 的
                # 格式一致 —— 两边不一致就会出现同一节点的两个 plan key。
                try:
                    key = '%s_k%04db_h%d' % (GRP, int(k), i + 1)
                except Exception:
                    key = '%s_k%sb_h%d' % (GRP, k, i + 1)
                hb0 = int(h.get('b0') or (GRPBASE + (int(k) - 1) * CHUNK + i * 10))
                hnb = int(h.get('nb') or 10)
                try:
                    hst = g('/theorems/%s' % htid).get('status')
                except Exception:
                    hst = None
                if hst == 'Proved':
                    continue
                if htid in inflight:
                    continue
                if key in claimed:
                    continue
                # 拆块条目可以自带 fok/emit/import_fw（按洞的量级选 ext4/ext5/ext6）；
                # 自带覆盖的条目，旧失败次数不计数（失败原因已变）。
                _own = bool(entry.get('fok') or entry.get('emit'))
                if fails.get(htid, 0) >= MAX_TRY and not _own:
                    log('%s 已失败 %d 次，放弃' % (key, fails[htid]))
                    continue
                _fok = str(entry.get('fok') or SPLIT_FOK)
                _emit = str(entry.get('emit') or SPLIT_EMIT)
                _imp = str(entry.get('import_fw') or '')
                todo.append({'key': key, 'tid': htid, 'b0': hb0, 'nb': hnb,
                             'fok': _fok, 'emit': _emit, 'import_fw': _imp})
                cur[key] = {'tid': htid, 'b0': hb0, 'nb': hnb, 'fok': _fok,
                            'emit': _emit, 'import_fw': _imp,
                            'link': entry.get('link', '')}
        # 拆块条目也要写进 plan（pipeline 从 plan 读 nb/fok/emit）
        try:
            json.dump(cur, open(PLAN, 'w'), indent=1, sort_keys=True)
        except Exception as e:
            log('plan write failed: %r' % repr(e)[:80])
    # 排序：失败过的 chunk 优先（战区尾巴上最容易拖住收口的就是它们），
    # 其次拆块半节点（它们卡着 link 的归约），最后按 key。
    todo.sort(key=lambda x: (x.get('prio', 1), 0 if '_h' in x['key'] else 1, x['key']))
    room = max(0, a.cap - len(inflight))
    todo = todo[:min(a.max, room)]
    log('todo=%d（在飞 %d，本轮额度 %d）' % (len(todo), len(inflight), room))
    json.dump({'matrix': todo, 'plan': {t['key']: {'tid': t['tid'], 'b0': t['b0']} for t in todo}},
              open(OUT, 'w'), indent=1)
    # 把本次待办并入认领表（union），别的 worker 会据此避让
    try:
        if a.no_claim:
            raise StopIteration
        cpath = os.path.join(WD, os.environ.get('P2M_CLAIMS_FILE', 'local_claims_grp17.json'))
        cur = {}
        if os.path.exists(cpath):
            cur = json.load(open(cpath))
        now = time.time()
        cur = {k: v for k, v in cur.items() if now - float(v.get('at', 0)) < CLAIM_TTL}
        # 失败块的认领一并从表里删掉（释放是全局的，别的 worker 也能立刻重派）
        cur, _rel = release_failed_claims(cur, ids, failed_tids)
        for t in todo:
            cur.setdefault(t['key'], {'b0': t['b0'], 'at': now, 'by': 'ci'})
        json.dump(cur, open(cpath, 'w'), indent=1)
    except Exception as e:
        log('认领表写入失败: %s' % repr(e)[:100])
    print(json.dumps(todo))
    # 动态矩阵：直接写 $GITHUB_OUTPUT，避免 shell 里嵌套引号被吃掉
    if a.github_output:
        gout = os.environ.get('GITHUB_OUTPUT')
        if not gout:
            log('GITHUB_OUTPUT 未设置，跳过矩阵输出')
        else:
            with open(gout, 'a', encoding='utf-8') as f:
                f.write('matrix=' + json.dumps(todo, separators=(',', ':')) + chr(10))
            log('已写矩阵到 %s（%d 项）' % (gout, len(todo)))


if __name__ == '__main__':
    main()
