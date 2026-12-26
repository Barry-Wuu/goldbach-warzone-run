#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自续跑：判断战区是否还有活，若有就派发下一轮 sweep。

为什么需要它：GitHub 的 schedule(cron) 在这个仓库上从未触发过一次
（事件统计为 0），所以战区清扫只能靠 workflow_dispatch 手动推进。
与其依赖平台调度，不如让 CI 自己在上一轮结束后派发下一轮，形成闭环。

安全阀：
  * 只有「还有未证 chunk」才续跑；战区清空后自然停止，不会无限循环。
  * 每次续跑都写一行计数到 state/rechain_log.json，异常时可审计。
  * 派发用 GITHUB_TOKEN（仓库 secret），失败只记日志不阻塞。
"""
import json, os, sys, time, urllib.request, urllib.error

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g

GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'


def log(*a):
    print('[rechain %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def remaining_chunks():
    """统计仍需证的 chunk 数（Open 且区块未被证过）。"""
    ids_file = os.environ.get('P2M_IDS_FILE', 'all_grp17_ids.json')
    links_file = os.environ.get('P2M_LINKS_FILE', 'open_links_grp17.json')
    grp = os.environ.get('P2M_GRP', 'grp17')
    base = int(os.environ.get('P2M_GRPBASE', '52640000'))
    chunk = 20
    ids = {}
    try:
        ids = json.load(open(os.path.join(WD, ids_file)))
    except Exception:
        pass
    if not ids:
        return 0
    # 已证缓存入库后（proved_cache_<grp>.json 由 dispatch 每轮写入），
    # 续跑不必再逐个查 2000 个 chunk 的状态 —— 实测那要 200-400s，
    # 而这一段正好卡在「上一轮结束 → 下一轮开始」的接缝上。
    cache_path = os.path.join(WD, os.environ.get('P2M_PROVED_CACHE',
                                                 'proved_cache_%s.json' % grp))
    try:
        cache = json.load(open(cache_path))
    except Exception:
        cache = {}
    if cache:
        left = [k for k in ids if k not in cache]
        log('已证缓存 %d 条，待证 %d 个（未逐查平台）' % (len(cache), len(left)))
        return len(left)
    # 区块索引（按区间标题检索建立）：已证区块不再计数。
    # 索引里同一区间可能有多个平行节点（v2 变体等），任一 Proved 即算已证。
    bidx = {}
    try:
        import p2m_block_search as BS
        bidx = BS.load(os.environ.get('P2M_BLOCK_INDEX', 'block_index.json'))
    except Exception as e:
        log('block index unavailable: %r' % (e,))
    from concurrent.futures import ThreadPoolExecutor

    def q(kv):
        k, tid = kv
        try:
            return k, g('/theorems/' + tid).get('status')
        except Exception:
            return k, None

    opens = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        for k, st in ex.map(q, list(ids.items())):
            if st != 'Open':
                continue
            try:
                n = int(str(k).rstrip('b'))
            except ValueError:
                continue
            blo = base + (n - 1) * chunk
            if bidx:
                import p2m_block_search as BS2
                covered, _cname = BS2.covered_by_proved(bidx, blo, chunk)
                if covered:
                    continue
            opens += 1
    return opens


def dispatch(workflow, inputs=None):
    tok = os.environ.get('GITHUB_TOKEN', '').strip()
    if not tok:
        log('no GITHUB_TOKEN, skip dispatch')
        return False
    body = json.dumps({'ref': 'main', 'inputs': inputs or {}}).encode()
    req = urllib.request.Request(
        '%s/repos/%s/actions/workflows/%s/dispatches' % (GH, REPO, workflow),
        data=body, method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok,
                 'Accept': 'application/vnd.github+json'})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        log('dispatch %s HTTP %s' % (workflow, r.status))
        return True
    except urllib.error.HTTPError as e:
        log('dispatch FAIL %s: %s' % (e.code, e.read().decode()[:200]))
        return False
    except Exception as e:
        log('dispatch EXC: %r' % (e,))
        return False


def main():
    # 2026-12-19: 默认值从 sweep-grp19.yml 改为空——避免新 workflow 忘设 P2M_WORKFLOW 时误触发已停用的 grp19。
    # 空值时下方直接跳过 dispatch（只记录 remaining，不续跑）。
    wf = os.environ.get('P2M_WORKFLOW', '').strip()
    # 父节点已 Proved 即战区收官：不再续跑，避免空转（用户 2026-12-18 定的规则）
    ptid = os.environ.get('P2M_PARENT_TID', '').strip()
    if ptid:
        try:
            if g('/theorems/%s' % ptid).get('status') == 'Proved':
                log('父节点 %s 已 Proved —— 战区收官，不再续跑' % ptid)
                return 0
        except Exception as e:
            log('父节点状态查询失败 %r' % (e,))
    n = remaining_chunks()
    log('remaining chunks: %d' % n)
    st_dir = os.path.join(WD, 'state')
    os.makedirs(st_dir, exist_ok=True)
    log_path = os.path.join(st_dir, 'rechain_log.json')
    hist = []
    try:
        hist = json.load(open(log_path))
    except Exception:
        hist = []
    hist.append({'at': time.time(), 'remaining': n})
    hist = hist[-200:]
    try:
        json.dump(hist, open(log_path, 'w'), indent=1)
    except Exception:
        pass
    if n <= 0:
        # chunk 全证了，但终局还要 link 归约 / 父归约（平台裁决有 1-4 分钟延迟）。
        # 父节点仍未 Proved（前面已查），说明还没归约完，继续续跑让 sweep 再提交/等待；
        # 用 idle 计数防死循环（同一 grp 最多 30 轮空转后停）。
        grp = os.environ.get('P2M_GRP', 'grp')
        idle_f = os.path.join(st_dir, 'rechain_idle_%s.json' % grp)
        try:
            idle = int(json.load(open(idle_f)))
        except Exception:
            idle = 0
        if ptid and idle < 30:
            try:
                json.dump(idle + 1, open(idle_f, 'w'))
            except Exception:
                pass
            log('chunks 已清空但父节点未 Proved —— 终局续跑第 %d 轮（link/父归约）' % (idle + 1))
        else:
            log('no work left, stop chaining' + (' (idle 超 30 轮)' if ptid else ''))
            return 0
    else:
        # 有活干：重置 idle 计数
        try:
            idle_f = os.path.join(st_dir, 'rechain_idle_%s.json' % os.environ.get('P2M_GRP', 'grp'))
            if os.path.exists(idle_f):
                os.remove(idle_f)
        except Exception:
            pass
    if not wf:
        log('P2M_WORKFLOW 未设置——跳过 dispatch（不再默认续跑 grp19）')
        return 0
    inputs = {'max_chunks': os.environ.get('P2M_MAX_CHUNKS', '12')}
    # 方案 B：把并行窗口（prep_next）预取好的矩阵带给下一轮，
    # 下一轮就不必在关键路径上重做区块索引刷新 + dispatch。
    # 只认「并行窗口上传的 artifact」里的矩阵（next/ 目录）。
    # 注意：仓库根目录的 plan_run.json 是**本轮** dispatch 的派工单（sweep job 会提交它），
    # 拿它当下一轮的预取矩阵 = 把本轮在飞的块再派一遍（重复证明）。
    cands = []
    env_nxt = os.environ.get('P2M_PLAN_NEXT', '').strip()
    if env_nxt:
        cands.append(env_nxt)
    cands += [os.path.join(WD, 'next', 'plan_run.json'),
              os.path.join(WD, 'next', 'plan_run_next.json')]
    m = []
    for c in cands:
        try:
            d = json.load(open(c, encoding='utf-8'))
        except Exception:
            continue
        mm = d.get('matrix') or []
        if mm:
            m = mm
            log('预取矩阵来自 %s' % c)
            break
    if m:
        inputs['pref_matrix'] = json.dumps(m, separators=(',', ':'))
        log('带上预取矩阵 %d 项（%d 字节）' % (len(m), len(inputs['pref_matrix'])))
    else:
        log('没有可用的预取矩阵 -> 下一轮走完整准备段')
    if not dispatch(wf, inputs):
        return 1
    log('chained next run of %s (remaining %d)' % (wf, n))
    # 舰队看门狗心跳：GitHub 的 cron 在本仓库从不触发（事件统计 0），
    # 所以每轮 sweep 的 rechain 顺带派一次 guard —— 舰队全灭时 guard 会重拉 worker。
    dispatch('kaggle-p8-guard.yml', {})
    return 0


if __name__ == '__main__':
    sys.exit(main())