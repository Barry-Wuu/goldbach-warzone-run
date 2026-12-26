#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速并行版 chunk pipeline：20 个块并行 + 快因子分解（p2m_fastfactor）。

与 p2m_chunk_pipeline_gen.py 的唯一差别是 stage1 用线程池并发跑各块
（每块是独立子进程，互不影响），输出与串行版逐字节一致。
用法: python p2m_chunk_pipeline_par.py <plan_key> [workers]
"""
import json, os, sys, subprocess, time
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, submit_solution

PY = sys.executable
NL = chr(10)   # GITHUB_STEP_SUMMARY 里用的换行
TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
STATE_DIR = os.path.join(WD, 'state')
PLAN = os.path.join(WD, os.environ.get('P2M_PLAN', 'chunk_plan_grp17.json'))
KEY = sys.argv[1]
# 区块级已证守卫：同一段区块可能有多份平行节点（v2 变体、b 变体、重建节点）。
# 只要这段区块已被某个 Proved 节点覆盖，就不要重复证明。
GUARD_LINKS = os.environ.get('P2M_GUARD_LINKS', '')
GUARD_INDEX = os.environ.get('P2M_BLOCK_INDEX', 'block_index.json')


def block_already_proved(b0, nb):
    # 返回 (是否已证, 覆盖它的 Proved 节点名)。守卫不可用时返回 (False, None)。
    if not GUARD_LINKS or not os.path.exists(GUARD_LINKS):
        return False, None
    try:
        import p2m_block_search as BS
        # chunk 阶段只读缓存索引（无网络），索引由 sweep 阶段按区间标题检索刷新
        idx = BS.load(GUARD_INDEX)
        return BS.covered_by_proved(idx, b0, nb)
    except Exception as e:
        log('guard unavailable: %r' % (e,))
        return False, None
WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 4
NB = 20
# 注意用 `or` 兜底：workflow 里普通 chunk 的 P2M_FOK/P2M_EMIT 会渲染成空串，
# 用 os.environ.get(k, default) 会得到空串（而不是默认值），后面就再也兜不住了。
# 默认用最宽档 ext6：共享框架 Def_RSFrame_lib 的 fOK 上限本来就是 15425888400
# （= 124200#），Lean 侧能验的 fr，生成侧却自己先卡在 1350048048 拒掉 ——
# 2026-12-21 grp22 s70/s76 的两个覆盖洞（块 53874831 / 53877852）就是这么来的。
EXT_FOK = os.environ.get('P2M_FOK') or '15425888400'
EMIT = os.environ.get('P2M_EMIT') or 'emit_cover20_tight_ext6.py'
# 战区级默认档位：P2M_DEF_FOK / P2M_DEF_EMIT 覆盖上面的默认值
# （matrix 里的 nb/fok/emit 为空时回落到这里）。
# grp08 用 ext6（素数池 124200#、fOK 上限 15425888400）作为默认：
# 它是最宽的一档，20 块 + run5 省流后证明体 885 KB，稳在 1 MB 上限内。
DEF_FOK = os.environ.get('P2M_DEF_FOK') or EXT_FOK
DEF_EMIT = os.environ.get('P2M_DEF_EMIT') or EMIT
# 覆盖洞（no restorable q）时的**自愈阶梯**（从窄到宽，逐级重跑整个 chunk）：
#   ext6: fOK 15425888400（= 124200#），框架 Def_RSFrame_lib
#   ext7: fOK 24869920803（= 157702^2 - 1），框架 Def_RSFrame_ext7b
#         （平台已发布：fOK 24870236208 略宽，15-bit pairs / 19-bit stride，
#          Cov/Inv/seg/seg_sound/fin_sound/finOK/inv_init/block_of_cov 名字齐全，
#          本地 20 块解 905 KB，稳在 1 MB 内）
# ext3（1773504768）**不够** —— 2026-12-21 实测块 53874831 的洞需要
# fr=1980546703，ext3 依旧过不了。
FOK_LADDER = [
    ('15425888400', 'emit_cover20_tight_ext6.py', 'RSFrame_lib'),
    ('24869920803', 'emit_cover20_tight_ext7.py', 'RSFrame_ext7b'),
    # ext8：池 436000#、fOK 190096872000（= 436001^2 - 1）、阶乘层 660!。
    # 2026-12-26 加：part_11 grp05 s02 的 k0391b_h1 洞 N=60167809449778（块 60167809）
    # 在 ext7 的 fOK 2.49e10 下无解，本地二分实测要 >= 1.9e11。
    # 框架暂时只能 inline（平台还没有 ext8 的共享框架定义）：10 块 ~520 KB < 1 MB。
    # 2026-12-26：ext8 框架已发布为平台定义 Def_RSFrame_ext8（池 436000#、fOK 190096872000）。
    # 20 块 inline 会超 token scanner 的 1 MB 上限（CI 的直证提交被 soundness guard 拒），
    # 所以 ext8 走 import 模式；框架定义不进证明体预算。
    ('190096872000', 'emit_cover20_tight_ext8.py', 'RSFrame_ext8'),
]
WIDE_FOK = FOK_LADDER[0][0]
WIDE_EMIT = FOK_LADDER[0][1]


def next_rung(cur_fok):
    # 阶梯里第一个比 cur_fok 更宽的档；已经到顶则 None。
    c = int(cur_fok)
    for fok, emit, fw in FOK_LADDER:
        if int(fok) > c:
            return fok, emit, fw
    return None
# ext4：素数池 77383#、fOK 上限 5988285455（= 77384^2 - 1）
# PR 字面量比 ext2 大 12.7 KB，**20 块装不下 1 MB**，所以 ext4 只用于
# 拆成 10 块（nb=10）的节点，由 plan 里的 nb/fok/emit 指定。


def log(msg):
    print('[%s][%s] %s' % (time.strftime('%H:%M:%S'), KEY, msg), flush=True)


def st_path():
    return os.path.join(STATE_DIR, 'chunk_%s.json' % KEY)


def load_st():
    p = st_path()
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_st(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(st, open(st_path(), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


BASE_BOUND = 0
IMPORT_FW = ''


def run(script, arg):
    env = dict(os.environ)
    env['P2M_EXT_FOK'] = EXT_FOK
    env['P2M_NB'] = str(NB)
    # run5：Me 掩码尾部连续 '5' 游程压成递归表达式（省 ~1.05 KB/块，20 块 ~21 KB）。
    # 由 P2M_RUN5 开关透传（默认 off 保持裸 hex 字面量，行为不变）。
    if os.environ.get('P2M_RUN5'):
        env['P2M_RUN5'] = os.environ['P2M_RUN5']
    if IMPORT_FW:
        env['P2M_IMPORT_FRAMEWORK'] = IMPORT_FW
    if BASE_BOUND:
        env['P2M_BASE_BOUND'] = str(BASE_BOUND)
    r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    if r.returncode != 0:
        raise RuntimeError('%s %s exit=%d\n%s' % (script, arg, r.returncode, out[-3000:]))
    return out


def block_job(B):
    wp = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
    msg = 'B%d cached' % B
    if not os.path.exists(wp):
        out = run('p2m_block_cover_fast.py', B)
        key = [l for l in out.splitlines() if 'after prune' in l]
        msg = 'B%d %s' % (B, key[-1].strip() if key else 'done')
    run('p2m_pack_tight23.py', B)   # 无论是否缓存，都必须打包
    return msg


def main():
    global BASE_BOUND, NB, EXT_FOK, EMIT
    plan = json.load(open(PLAN, encoding='utf-8'))
    info = plan.get(KEY, {})
    tid = os.environ.get('P2M_TID') or info.get('tid')
    B0 = int(os.environ.get('P2M_B0') or info.get('b0'))
    # 半块任务（拆成 10 块的节点）在 plan 里带 nb/fok/emit：
    #   nb=10  -> 这个节点只覆盖 10 个块
    #   fok    -> 证书的 fOK 上限（宽池用 5988285455）
    #   emit   -> 打包脚本（ext4）
    # 优先取 matrix 传下来的环境变量（P2M_NB/P2M_FOK/P2M_EMIT）：
    # 2026-12-19 实测踩坑 —— plan 的 key 与 matrix key 不一致时 plan 查不到，
    # 参数静默回落到默认 ext2（池子只有 3.2 万），宽池半节点照样按窄池跑，
    # 直接在覆盖洞上失败（还查不到原因）。
    NB = int(os.environ.get('P2M_NB') or info.get('nb') or 20)
    EXT_FOK = str(os.environ.get('P2M_FOK') or info.get('fok') or DEF_FOK)
    EMIT = str(os.environ.get('P2M_EMIT') or info.get('emit') or DEF_EMIT)
    # 框架作为平台 Definition 导入（solution 只内联参数）：
    # 2026-12-19 另一会话做出的改造，grp16 上已验证 ACCEPTED。
    # 宽池模板（ext4/5/6）的 PR 字面量比 ext2 大十几 KB，20 块时内联框架会超 1 MB，
    # 导入定义后只留数据，省 50+ KB，正好把 20 块宽池塞回上限内。
    global IMPORT_FW
    IMPORT_FW = str(os.environ.get('P2M_IMPORT_FW') or info.get('import_fw')
                    or os.environ.get('P2M_DEF_IMPORT_FW') or '')
    if not tid or not B0:
        raise RuntimeError('no tid/b0 for %s (plan=%s)' % (KEY, info))
    # 整 chunk 共用一份基准素数表（取最后一块的界，是前面各块的超集）
    BASE_BOUND = int(((B0 + NB) * 1000000) ** 0.5) + 2
    st = load_st()
    st['tid'] = tid
    log('start B0=%d range=[%d,%d) workers=%d' % (B0, B0, B0 + NB - 1, WORKERS))

    t = g('/theorems/' + tid)
    if t.get('status') == 'Proved':
        st['status'] = 'ACCEPTED'
        st['skipped'] = 'already Proved'
        save_st(st)
        log('node already Proved, skip')
        return

    # 区块级守卫：同区间的兄弟节点可能已 Proved，重复证明纯浪费核验额度
    if not st.get('certs_done'):
        covered, cname = block_already_proved(B0, NB)
        if covered:
            st['status'] = 'ACCEPTED'
            st['skipped'] = 'block already proved by ' + str(cname)
            save_st(st)
            log('block [%d,%d) already proved by %s, skip' % (B0, B0 + NB, cname))
            return

    if not st.get('certs_done'):
        t0 = time.time()
        blocks = list(range(B0, B0 + NB))
        for attempt in range(len(FOK_LADDER) + 1):
            try:
                with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                    for msg in ex.map(block_job, blocks):
                        log(msg)
                break
            except RuntimeError as e:
                # 只有「覆盖洞」才自愈：换一个更宽的证书池 + 对应框架重跑本 chunk。
                # 阶梯到顶（ext7）仍是洞 -> 报错，那属于记录布局层面的问题，
                # 靠放宽 fr 上限解决不了。
                if 'no restorable q' not in str(e):
                    raise
                nxt = next_rung(EXT_FOK)
                if nxt is None or attempt >= len(FOK_LADDER):
                    raise
                fok, emit, fw = nxt
                log('出现覆盖洞：放宽 fr 上限到 %s（框架 %s）并重跑本 chunk'
                    % (fok, fw))
                EXT_FOK = fok
                EMIT = emit
                IMPORT_FW = fw
                for B in blocks:
                    for suf in ('_walk23.json', '_packed.json'):
                        pp = os.path.join(WD, 'p2m_block_%d%s' % (B, suf))
                        if os.path.exists(pp):
                            os.remove(pp)
                st.pop('certs_done', None)
        st['certs_done'] = True
        st['certs_secs'] = round(time.time() - t0)
        save_st(st)
        log('certs done in %ds (fok=%s)' % (st['certs_secs'], EXT_FOK))

    sol = os.path.join(WD, 'p2m_sol_chunk_%d.lean' % B0)
    if not os.path.exists(sol) or st.get('resubmit') or st.get('emit') != EMIT:
        t1 = time.time()
        out = run(EMIT, B0)
        log(out.strip().splitlines()[-1])
        nb = os.path.getsize(sol)
        if nb > 1048576:
            raise RuntimeError('solution too large: %d bytes' % nb)
        st['bytes'] = nb
        import hashlib
        st['md5'] = hashlib.md5(open(sol, 'rb').read()).hexdigest()
        # 投递前不再本地重放自检（2026-12-19 用户决定）：直接交给平台 verify 裁决，
        # 省掉每块一次 verify_sol 的 CPU 与可能的误杀（本地重放失败会整块不提交）。
        st['emit_secs'] = round(time.time() - t1)
        st['emit'] = EMIT
        st['fok'] = EXT_FOK
        st.pop('resubmit', None)
        save_st(st)

    expl = ('Direct certificate for %d consecutive blocks %d-%d: a minimum '
            'covering set of Pocklington-certified primes q (complete divisor '
            'search, R<2^23, f<2^15), packed in a compact 39+19 bit layout and '
            'replayed by %d decide +kernel segments; solution follows by '
            'RSFrame.block_of_cov.' % (NB, B0, B0 + NB - 1, NB))
    MAX_TRY = 3
    try_no = st.get('try', 0)
    # NOWAIT 模式：只短轮询一小会，拿到早期错误就处理；否则直接退出，
    # 平台侧继续验证，runner 立刻释放给下一个 chunk。
    NOWAIT = int(os.environ.get('P2M_NOWAIT', '1'))
    WAIT_SEC = int(os.environ.get('P2M_WAIT_SEC', '150'))
    t0 = time.time()
    while st.get('status') not in TERM:
        if st.get('sid') is None or st.get('status') in ('ERROR', 'FAILED', 'RETRY'):
            # 协作幂等：重投前先查节点——在证中途被别人证完的直接视为已完成
            t2 = g('/theorems/' + tid)
            if t2.get('status') == 'Proved':
                st['status'] = 'ACCEPTED'
                st['skipped'] = 'proved by others mid-flight'
                save_st(st)
                log('node proved by another session mid-flight -> done')
                break
            if try_no >= MAX_TRY:
                raise RuntimeError('give up after %d tries: %s'
                                   % (try_no, (st.get('error') or '')[:300]))
            try_no += 1
            st['try'] = try_no
            st.pop('sid', None)
            sid, status = submit_solution(tid, sol, expl)
            if not sid:
                raise RuntimeError('submit failed: %s' % status)
            st['sid'] = sid
            st['status'] = 'PENDING'
            save_st(st)
            log('submitted %s (try %d)' % (sid, try_no))
            t0 = time.time()
        v = g('/verify?submission_id=' + st['sid'])
        s2 = v.get('status')
        if s2 and s2 != st.get('status'):
            st['status'] = s2
            save_st(st)
            log('status %s' % s2)
        # 终态先判、再判 NOWAIT 超时退出（2026-12-27）：
        # WAIT_SEC=0 时 NOWAIT 几乎立刻成立，若它排在前面会把平台当场的
        # ACCEPTED/FAILED 覆写成 SUBMITTED，把「秒回的硬错误」洗掉。
        if s2 in TERM:
            if s2 == 'ACCEPTED':
                st['secs'] = round(time.time() - t0)
                save_st(st)
                log('ACCEPTED in %ds' % st['secs'])
                break
            st['error'] = (v.get('error_message') or '')[:1500]
            if s2 in ('ERROR', 'FAILED'):
                # 平台侧瞬时错误（排队超时、存储失败、guard 词法超时等）：换个 submission id 重投。
                # 退避 45 s 再投：guard 的词法扫描超时是负载相关的，连着投容易再撞同一个坑
                # （2026-12-23 实测：同一份内容 01:48 被 guard 拒，02:15 再投就过了）。
                st['status'] = 'RETRY'
                save_st(st)
                log('transient %s -> resubmit in 45s: %s' % (s2, st['error'][:200]))
                time.sleep(45)
                continue
            save_st(st)
            raise RuntimeError('%s: %s' % (s2, st['error'][:300]))
        if NOWAIT and (time.time() - t0) > WAIT_SEC:
            log('NOWAIT: leave verification to platform (status %s)' % st.get('status'))
            st['status'] = 'SUBMITTED'
            save_st(st)
            break
        time.sleep(15)

    summ = os.environ.get('GITHUB_STEP_SUMMARY')
    if summ:
        with open(summ, 'a', encoding='utf-8') as f:
            f.write('### chunk %s' % KEY + NL + NL)
            f.write('- blocks: %d-%d' % (B0, B0 + NB - 1) + NL)
            f.write('- solution bytes: %s' % st.get('bytes') + NL)
            f.write('- md5: %s' % st.get('md5') + NL)
            f.write('- certs secs: %s' % st.get('certs_secs') + NL)
            f.write('- tries: %s' % st.get('try', 1) + NL)
            f.write('- verdict: %s' % st.get('status') + NL)


if __name__ == '__main__':
    main()
