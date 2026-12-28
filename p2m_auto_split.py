#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动拆块守护：CI 里 chunk job 因覆盖洞失败时，自动建两个 10 块半节点并登记。

为什么需要
----------
chunk job 的 ext2 -> ext3 回退只能救回「fr <= 1.77e9」的洞；再宽的洞
（需要 POOL >= 45k）ext3 也救不了，而 ext4 宽池模板的 PR 字面量比 ext2 大 12.7 KB，
20 块一个文件塞不进 1 MB 上限。唯一出路是把该 chunk 拆成两个 10 块半节点
（10 块 + ext4 ≈ 555 KB），由 CI 用宽池证掉。

流程
----
  1) 扫最近若干个 CI run 的失败 chunk job 日志，找 'no restorable q for hole'
  2) 该 chunk 还没被拆、且节点仍是 Open -> 建两个半节点（submit-problem）
  3) 轮询到半节点 tid，写进 split_chunks_<zone>.json + chunk_plan_<zone>.json
  4) 把这两个文件推上仓库（CI 下一轮就会派工证它们）
  5) link 归约由 p2m_sweep.py 的 expand_split() 自动从 25 分支变 26 分支

命名坑（2026-12-19 踩过，代价是 k0082b 拆了却没登记、每轮白跑）
----------------------------------------------------------------
平台检索对长名分词后不匹配：名字 'grp05_k0082b_h1' 用 q='k0082b_h1' 查得到，
但节点若实际叫 'grp05_82b_h1' 就查不到（检索按实际名字分词）。
建节点、查 tid、写 plan 三处必须用**同一套名字**，否则永远查不到自己刚建的节点。
本脚本把三处统一到 '%s_k%04db_h%d'，同时兼容历史遗留的 '%s_%db_h%d' 命名。

用法: python auto_split.py [--loop 180]   # 默认常驻，每 3 分钟扫一轮
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, urllib.error, base64

WD = os.environ.get('P2M_AUTOSPLIT_WD', '/workspace/warzone')
# GitHub token：优先环境变量，其次上一版会话留下的 act.py，最后本仓 .env。
# （2026-12-19 起沙箱是干净的，act.py 不在，改成多级兜底才能直接跑。）
TOK = os.environ.get('GITHUB_TOKEN', '')
if not TOK:
    try:
        TOK = open('/workspace/.work/act.py').read().split("TOK='")[1].split("'")[0]
    except Exception:
        for ln in open('/workspace/warzone/.env', encoding='utf-8'):
            if ln.startswith('GITHUB_TOKEN='):
                TOK = ln.split('=', 1)[1].strip()
                break
GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'
H = {'User-Agent': 'x', 'Authorization': 'Bearer ' + TOK}
# API key：优先环境变量（CI 的 secret P2M_API_KEY），
# 其次本地凭证文件。
# 2026-12-24 修：原来硬编码读 /workspace/prove2me_workspace/credentials.json，
# CI 里没有这个路径 -> 每次都抛 FileNotFoundError（workflow 里用 || true 兜住了，
# 于是 auto_split 在 CI 里一直是静默 no-op，出洞的自愈根本没跑）。
PY_API_KEY = os.environ.get('P2M_API_KEY', '').strip()
if not PY_API_KEY:
    for _p in ('/workspace/prove2me_workspace/credentials.json',
               os.path.expanduser('~/credentials.json')):
        try:
            PY_API_KEY = json.load(open(_p, encoding='utf-8'))['api_key']
            break
        except Exception:
            continue
if not PY_API_KEY:
    raise SystemExit('no P2M_API_KEY (env or credentials.json)')
os.environ['P2M_API_KEY'] = PY_API_KEY
sys.path.insert(0, WD)
from p2m_ci_api import g, post, submit_solution

ZONE = os.environ.get('P2M_ZONE', 'grp04')
PREP = os.environ.get('P2M_PREP', 'p2m_grp05_prep')
PLAN_NAME = os.environ.get('P2M_PLAN_NAME', 'chunk_plan_grp05.json')
# 半块（10 块）仍出洞时的升级目标：ext5 宽池（池 114031#、fOK 13003297023）
EXT5_EMIT = 'emit_cover20_tight_ext5.py'
EXT5_FOK = '13003297023'
# ext7 终极宽池（池 157701#、fOK 24869920803）：ext5 也救不回来的洞升级到这里
EXT7_EMIT = 'emit_cover20_tight_ext7.py'
EXT7_FOK = '24869920803'
# ext8 宽池（池 436000#、fOK 190096872000 = 436001^2 - 1）：ext7 也救不回来的洞升级到这里。
# 2026-12-26：part_11 grp05 s02 的 k0391b_h1 洞 N=60167809449778（块 60167809），
# 本地二分实测需要 F_LIMIT >= 1.9e11（ext7 的 2.49e10 不够）。
# ext8 的 PR 字面量 ~157 KB（ext7 的 2.8 倍），10 块 inline 框架 ~520 KB，稳在 1 MB 内。
EXT8_EMIT = 'emit_cover20_tight_ext8.py'
EXT8_FOK = '190096872000'
REG = os.path.join(WD, 'split_chunks_%s.json' % ZONE)
PLAN = os.path.join(WD, PLAN_NAME)

# ---- 编译超时拆块（用户 2026-12-27 授权）--------------------------------
# 平台对单个 solution 模块的编译有 300 s 硬上限。20 块 chunk 的证明体约
# 810~880 KB（框架已走共享 Definition，只剩每块独享数据 ~40 KB x 20），
# 平台负载高的时候编译压线超时 -> 提交被拒收 -> 块一直 Open -> link 收不了口。
# 拆成两个 10 块半节点后模块约 440 KB，编译时间约减半，稳在上限内。
# 「一次性通过、未超时的 20 块节点不拆」—— 判据是**平台最新一条提交**
# 报了编译超时，且节点至今仍不是 Proved。
TIMEOUT_MARK = 'module compilation timed out'
# 半节点沿用**和原 chunk 同一个素数池**（ext6 + 共享框架 RSFrame_lib）：
# 拆块的原因是模块体积，不是覆盖洞，池子不该变窄（变窄会引入新洞）。
TIMEOUT_SPEC = {'fok': '15425888400', 'emit': 'emit_cover20_tight_ext6.py',
                'import_fw': 'RSFrame_lib'}


def plan_grp_prefix():
    """战区 chunk key 的前缀（'grp05'）—— 与文件作用域名 ZONE（'grp05p11'）不是一回事。

    2026-12-25 修：原来用 ZONE 去匹配 CI 的 chunk job 名（'chunk (grp05_k0391, ...)'），
    正则 'grp05p11_k(\d+)' 永远匹配不上，于是出洞自愈在 part_11 从来没触发过
    （每轮 sweep 都打「扫描到出洞 chunk: 无」），k0391 就一直卡在覆盖洞上。
    现在从 plan 的 key 反推前缀（最稳），拿不到再用 P2M_GRP 兜底。
    """
    try:
        d = json.load(open(PLAN, encoding='utf-8'))
    except Exception:
        d = {}
    for k in d:
        if '_k' in k:
            return k.rsplit('_k', 1)[0]
    return os.environ.get('P2M_GRP', '').strip() or ZONE


GRP = plan_grp_prefix()


def log(*a):
    print('[autosplit %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def load_prep(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location('prep_' + name, os.path.join(WD, name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PREPM = load_prep(PREP)
PREFIX = PREPM.PREFIX
BASE = PREPM.BASE
CHUNK = PREPM.CHUNK


def half_names(kn):
    """半节点的**平台实际名字**：规范名（补零、带 k）+ 历史遗留名。

    建节点一律用规范名；查 tid 两种都查 —— 历史遗留名（grp05_82b_h1）是
    早期脚本建的，检索时只能用它的原名才查得到。
    """
    return ['%sk%04db_h%d' % (PREFIX, kn, h) for h in (1, 2)],            ['%s%db_h%d' % (PREFIX, kn, h) for h in (1, 2)]


def find_tid(name):
    """按名字找 tid。平台检索对长名分词后不匹配，所以多试几种查询串。"""
    cands = ['_'.join(name.split('_')[-2:])]
    tail = name.split(PREFIX)[-1].lstrip('_')
    cands.append(tail)
    cands.append(name)
    for q in cands:
        for off in (0, 100):
            try:
                r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (q, off))
            except Exception:
                break
            ths = r.get('theorems') or []
            for t in ths:
                if t.get('theorem_name') == name:
                    return t.get('theorem_id')
            if len(ths) < 100:
                break
    return None


def find_tid_any(names):
    for nm in names:
        tid = find_tid(nm)
        if tid:
            return nm, tid
    return None, None


def gh(path, method='GET', data=None):
    body = json.dumps(data).encode() if data is not None else None
    try:
        r = urllib.request.urlopen(urllib.request.Request(GH + path, data=body, method=method,
                                                          headers=H), timeout=180)
        t = r.read().decode()
        return json.loads(t) if t.strip() else {}
    except urllib.error.HTTPError as e:
        return {'__err': e.code, 'body': e.read().decode()[:200]}


def push(path, msg):
    d = gh('/repos/%s/contents/%s?ref=main' % (REPO, path))
    content = open(os.path.join(WD, path), 'rb').read()
    p = {'message': msg, 'content': base64.b64encode(content).decode(), 'branch': 'main'}
    if d.get('sha'):
        p['sha'] = d['sha']
    r = gh('/repos/%s/contents/%s' % (REPO, path), 'PUT', p)
    ok = r.get('content', {}).get('sha')
    log('push', path, '->', 'OK' if ok else str(r)[:160])
    return bool(ok)


def half_prob(kn, h, nm):
    b0 = BASE + (kn - 1) * CHUNK + (h - 1) * 10
    link = 's%02d' % ((kn - 1) // PREPM.NCHUNK + 1)
    return {
        'theorem_name': nm,
        'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d half %d of 2)'
                         % (b0, b0 + 9, ZONE, kn, h),
        'formal_statement': PREPM.theorem_body(PREPM.short(nm), b0, b0 + 10),
        'natural_language_statement': PREPM.natural_language(
            b0, b0 + 10,
            'one of the two contiguous 10-block halves of chunk %d of link %s' % (kn, link),
            PREPM.PREFIX + link),
        'preamble': PREPM.PREAMBLE,
        'source': PREPM.SOURCE,
        'tags': PREPM.TAGS,
    }


def failed_hole_chunks(max_runs=10):
    """返回 {chunk_key: (run_id, block)} —— ext2/ext3 都救不回来的洞。"""
    runs = gh('/repos/%s/actions/runs?per_page=%d' % (REPO, max_runs)).get('workflow_runs', [])
    out = {}
    for run in runs:
        jobs = gh('/repos/%s/actions/runs/%d/jobs?per_page=100' % (REPO, run['id'])).get('jobs', [])
        for j in jobs:
            if j.get('conclusion') != 'failure' or not j['name'].startswith('chunk'):
                continue
            # 2026-12-25 修：半节点的 key 带 _hN 后缀（grp05_k0391b_h1）。
            # 原来正则只吃 '\d+[a-z]?'，把 '_h1' 丢了 -> key 变成 'grp05_k0391b'，
            # ensure_split 走不到 '_h' 分支，半节点就永远升不到 ext5/ext7，
            # 一直卡在覆盖洞上（k0391b_h1 实测卡在这里）。
            m0 = re.search(r'%s_k(\d+[a-z]?(?:_h\d+)?)' % re.escape(GRP), j['name'])
            if not m0:
                continue
            key = '%s_k' % GRP + m0.group(1)
            if key in out:
                continue
            logtxt = subprocess.run(
                ['curl', '-sL', '-H', 'Authorization: Bearer ' + TOK,
                 GH + '/repos/%s/actions/jobs/%d/logs' % (REPO, j['id'])],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180).stdout.decode('utf-8', 'replace')
            m = re.search(r'no restorable q for hole \d+ \(block (\d+)\)', logtxt)
            if m:
                out[key] = (run['id'], int(m.group(1)))
    return out


def register(kn, halves, plan, reg, spec=None):
    """把两个半节点写进拆块登记 + plan（plan key 统一零填充）。

    spec=None      -> 覆盖洞场景（ext4 宽池，池子比 ext6 窄）；
    spec={fok,emit,import_fw} -> 编译超时场景（沿用原 chunk 的 ext6 池，
    只把块数减半）。池子不该因为拆块而变窄，否则会引入新的覆盖洞。
    """
    b0 = BASE + (kn - 1) * CHUNK
    spec = spec or {}
    reg[str(kn)] = {'b0': b0, 'halves': halves}
    for k in ('fok', 'emit', 'import_fw'):
        if spec.get(k):
            reg[str(kn)][k] = spec[k]
    json.dump(reg, open(REG, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    for i, h in enumerate(halves):
        plan['%s_k%04db_h%d' % (GRP, kn, i + 1)] = {
            'tid': h['tid'], 'b0': h['b0'], 'nb': 10,
            'fok': spec.get('fok') or '5988285455',
            'emit': spec.get('emit') or 'emit_cover20_tight_ext4.py',
            'import_fw': spec.get('import_fw') or '',
            # link 用本战区每 link 的 chunk 数（part_11 grp05 = 250；
            # 写死 25 会把半节点挂到错的 link 上，link 归约就接不上）
            'link': 's%02d' % ((kn - 1) // PREPM.NCHUNK + 1), 'name': h['name']}
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    push('split_chunks_%s.json' % ZONE, 'chore(%s): 自动拆块 %d（%s）'
         % (ZONE, kn, spec.get('why') or 'CI 覆盖洞'))
    push(PLAN_NAME, 'chore(%s): plan 纳入 %d 的半块任务' % (ZONE, kn))


def escalate_ext5(key):
    """半节点（10 块）仍然出洞：不继续拆，直接把 plan 切到 ext5 宽池。

    ext5 = 池 114031#、fOK 13003297023（114032^2-1），10 块文件约 536 KB 仍塞得进
    1 MB。2026-12-19 实测：grp05 的 k0014b_h1 / k0592b_h1 拆半 + ext4 后还差
    fr 1.14e10 ~ 1.20e10（ext4 上限 5.99e9），换 ext5 后两次都直接 Proved。
    """
    plan = json.load(open(PLAN, encoding='utf-8'))
    e = plan.get(key)
    if not e:
        log(key, 'plan 里没有条目，跳过')
        return False
    if e.get('emit') in (EXT5_EMIT, EXT7_EMIT, EXT8_EMIT):
        log(key, '已经是 ext5/ext7/ext8 仍失败 -> 只能人工看洞（可能要继续拆成 5 块）')
        return False
    try:
        st = g('/theorems/' + e['tid']).get('status')
    except Exception:
        st = None
    if st == 'Proved':
        log(key, '已被证过，不需要处理')
        return False
    e['emit'] = EXT5_EMIT
    e['fok'] = EXT5_FOK
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    push(PLAN_NAME, 'chore(%s): %s 半块升级 ext5 宽池（fOK %s）' % (ZONE, key, EXT5_FOK))
    log(key, '已切到 ext5（fOK %s），下一轮 CI 直接派工' % EXT5_FOK)
    return True


def escalate_ext7(key):
    """ext5（10 块）仍然出洞：升级到 ext7 终极宽池（池 157701#、fOK 24869920803）。

    ext7 覆盖 grp17-p4 s15b 的洞 n=53669108855746（min fr=24869837281，
    需要 POOL >= 157701）。10 块 inline 框架 ~500 KB，稳在 1 MB 内。
    """
    plan = json.load(open(PLAN, encoding='utf-8'))
    e = plan.get(key)
    if not e:
        log(key, 'plan 里没有条目，跳过')
        return False
    if e.get('emit') == EXT7_EMIT:
        log(key, '已经是 ext7 仍失败 -> 只能人工看洞')
        return False
    try:
        st = g('/theorems/' + e['tid']).get('status')
    except Exception:
        st = None
    if st == 'Proved':
        log(key, '已被证过，不需要处理')
        return False
    e['emit'] = EXT7_EMIT
    e['fok'] = EXT7_FOK
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    push(PLAN_NAME, 'chore(%s): %s 半块升级 ext7 终极宽池（fOK %s）' % (ZONE, key, EXT7_FOK))
    log(key, '已切到 ext7（fOK %s），下一轮 CI 直接派工' % EXT7_FOK)
    return True


def escalate_ext8(key):
    """ext7（10 块）仍然出洞：升级到 ext8 宽池（池 436000#、fOK 190096872000）。

    2026-12-26：part_11 grp05 s02 的 k0391b_h1 出洞 N=60167809449778（块 60167809），
    p<=5569 的 6 个表示在 ext7 的 fOK 2.49e10 下都不可认证；
    本地二分实测 F_LIMIT >= 1.9e11 该块才不���洞 -> POOL >= 436000#。
    ext8 的 PR 字面量 ~157 KB，10 块 inline 框架 ~520 KB（平台上限 1 MB）。
    """
    plan = json.load(open(PLAN, encoding='utf-8'))
    e = plan.get(key)
    if not e:
        log(key, 'plan 里没有条目，跳过')
        return False
    if e.get('emit') == EXT8_EMIT:
        log(key, '已经是 ext8 仍失败 -> 只能人工看洞')
        return False
    try:
        st = g('/theorems/' + e['tid']).get('status')
    except Exception:
        st = None
    if st == 'Proved':
        log(key, '已被证过，不需要处理')
        return False
    e['emit'] = EXT8_EMIT
    e['fok'] = EXT8_FOK
    e['import_fw'] = ''          # ext8 还没有平台共享框架定义 -> 内联
    json.dump(plan, open(PLAN, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    # **拆块登记表也要改**：chunk job 的 fok/emit 来自 matrix（= 登记表条目），
    # 不是 plan —— 只改 plan 的话 CI 还是会从 ext4 起步，浪费三轮 cover。
    try:
        reg = json.load(open(REG, encoding='utf-8'))
    except Exception:
        reg = {}
    kn = key.split('_k')[-1].split('b')[0]
    ent = reg.get(kn) or reg.get(str(int(kn))) if kn.isdigit() else None
    if ent is not None:
        ent['fok'] = EXT8_FOK
        ent['emit'] = EXT8_EMIT
        ent['import_fw'] = ''
        json.dump(reg, open(REG, 'w', encoding='utf-8'), indent=1, sort_keys=True)
        push(os.path.basename(REG), 'chore(%s): %s 拆块登记切到 ext8（fOK %s）'
             % (ZONE, key, EXT8_FOK))
    push(PLAN_NAME, 'chore(%s): %s 半块升级 ext8 宽池（fOK %s）' % (ZONE, key, EXT8_FOK))
    log(key, '已切到 ext8（fOK %s），下一轮 CI 直接派工' % EXT8_FOK)
    return True


def load_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def make_halves(key, kn, poll=30, gap=6):
    """建（或找回）两个 10 块半节点；返回 halves 列表或 None。

    幂等：上一轮可能已经把节点建好了，只是没查到 tid（平台发布/索引有延迟）。
    poll x gap 是等平台发布 tid 的窗口上限（默认 180 s）。
    """
    canon, legacy = half_names(kn)
    b0 = BASE + (kn - 1) * CHUNK
    halves = []
    for i in (0, 1):
        nm, t = find_tid_any([canon[i], legacy[i]])
        if t:
            log(key, '半节点已存在：', nm, '->', t)
            halves.append({'name': nm, 'tid': t, 'b0': b0 + i * 10, 'nb': 10})
    if len(halves) == 2:
        return halves
    if halves:
        log(key, '只找到 1 个半节点（%d），先不登记，等另一个发布出来' % len(halves))
        return None

    log(key, '建两个 10 块半节点')
    jids = [None, None]
    for i, h in enumerate((1, 2)):
        nm = canon[i]
        try:
            r = post('/submit-problem', {'problems': [half_prob(kn, h, nm)]})
        except Exception as e:
            log(key, '建 %s 失败: %r' % (nm, repr(e)[:120]))
            return None
        jobs = r.get('jobs') or []
        errs = r.get('errors') or []
        log('  ', nm, '->', '%d jobs' % len(jobs) if jobs else ('错误: %s' % str(errs)[:140]))
        if jobs:
            jids[i] = jobs[0].get('job_id')
        time.sleep(2)

    # 2026-12-28 提速：原来建完节点后**按名字搜** tid —— 要等平台的检索索引，
    # 实测每个半节点 ~27~39 s，两个半节点还串行轮询 -> 整块拆一次 ~50 s，
    # 300 s 的子预算一轮只拆得动 6 个（而一轮能扫出 48 个卡在编译超时的 chunk）。
    # 改成用 submit-problem 返回的 job_id 直接轮询 /publish-jobs/<job_id>：
    # 发布完成就带 theorem_id，不用等检索索引；两个半节点**并行**轮询。
    # 按名字搜只留作兜底（节点已存在 / 发布失败 / 没有 job_id）。
    got = [None, None]
    for attempt in range(poll):
        for i in (0, 1):
            if got[i]:
                continue
            jid = jids[i]
            fallback = not jid
            if jid:
                st = g('/publish-jobs/' + jid) or {}
                s = st.get('status')
                if s == 'PUBLISHED':
                    tid = st.get('theorem_id')
                    if tid:
                        got[i] = {'name': canon[i], 'tid': tid, 'b0': b0 + i * 10, 'nb': 10}
                        continue
                    fallback = True
                elif s in ('FAILED', 'ERROR'):
                    log('  ', canon[i], '发布失败:', str(st.get('error_message') or '')[:120])
                    fallback = True
            if fallback:
                nm, t = find_tid_any([canon[i], legacy[i]])
                if t:
                    got[i] = {'name': nm, 'tid': t, 'b0': b0 + i * 10, 'nb': 10}
        if got[0] and got[1]:
            break
        time.sleep(gap)
    for i in (0, 1):
        log('  ', canon[i], '->', (got[i] or {}).get('tid'))
    if not (got[0] and got[1]):
        return None
    return [got[0], got[1]]


def ensure_split(key):
    """给一个出洞的 chunk 建两个半节点；返回是否成功登记。"""
    # 半节点还出洞：先升 ext5，ext5 也不行再升 ext7
    if '_h' in key:
        plan = json.load(open(PLAN, encoding='utf-8'))
        cur = plan.get(key, {}).get('emit', '')
        if cur == EXT5_EMIT:
            return escalate_ext7(key)
        if cur == EXT7_EMIT:
            return escalate_ext8(key)
        if cur == EXT8_EMIT:
            log(key, '已经是 ext8 仍失败 -> 只能人工看')
            return False
        return escalate_ext5(key)
    k = key.split('_k')[1].rstrip('b')
    kn = int(k)
    try:
        reg = json.load(open(REG, encoding='utf-8'))
    except Exception:
        reg = {}
    if str(kn) in reg:
        return False
    plan = json.load(open(PLAN, encoding='utf-8'))
    tid = plan.get(key, {}).get('tid')
    if not tid:
        log(key, 'plan 里没有 tid，跳过')
        return False
    st = g('/theorems/%s' % tid).get('status')
    if st == 'Proved':
        log(key, '已经被证过（%s），不需要拆' % st)
        return False

    halves = make_halves(key, kn)
    if not halves:
        return False
    register(kn, halves, plan, reg)
    return True


def scan_timeout_chunks(pages=None):
    """{plan_key: {...}} —— 正卡在「模块编译 300s 超时」上的 chunk。

    为什么只能从平台提交流读、不能扫 CI 日志：
    chunk 作业用 WAIT_SEC=0 + NOWAIT，提交完就退出（runner 立刻放给下一个 chunk），
    平台的编译裁决要 ~300 s 后才到 —— 那时 job 早就没了，超时根本不会出现在
    CI 日志里。（'no restorable q for hole' 是本地算出来的，所以 CI 日志里有；
    编译超时是平台侧裁决，只有平台自己知道。）

    口径：
      * 窗口内**任何一条**提交报了编译超时 -> 该 chunk 撞过超时；
      * 该 chunk 现在**没有在飞**（最新一条不是 PENDING）-> 空闲等重派，
        下一轮就会再拿 877 KB 的模块去撞同一条 300 s 上限 -> 这时才拆；
      * 正在重试（PENDING）-> 本轮不动，等它的裁决；
      * 已经 ACCEPTED -> 节点 Proved，不拆（见 ensure_split_timeout）。

    为什么不能只看「最新一条」：sweep 每 7~10 min 才采一次平台状态，而
    「超时发生」到「重试被投出去」之间只有 ~2 min。只看最新一条的话，
    恰好在这 2 min 之外采样就永远看不到这次超时。所以按「窗口内出现过
    超时」来认，但用「当前没有在飞」来排除正在重试的块。
    """
    # 2026-12-28：扫描页数可配（env P2M_TIMEOUT_SCAN_PAGES）。
    # 默认 8 页 = 800 条提交，按当前舰队速率只覆盖 ~40-60 min。
    # 卡在编译超时上的 chunk 不会再被派工（派工跳过已登记拆块的 chunk），
    # 它们的那条超时提交会随时间滑出窗口 -> 永远扫不到、永远不拆。
    # grp18 用 40 页（~4000 条，3-4 h）。
    pages = int(pages or os.environ.get('P2M_TIMEOUT_SCAN_PAGES', '40'))
    newest = {}
    timeouts = {}
    for page in range(1, max(1, int(pages)) + 1):
        path = '/submissions?limit=100' if page == 1 else '/submissions?limit=100&page=%d' % page
        try:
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
            if tid not in newest:
                newest[tid] = s
            stt = (s.get('status') or '').upper()
            if stt in ('ERROR', 'FAILED', 'REJECTED'):
                msg = (s.get('error_message') or '')
                if TIMEOUT_MARK in msg.lower():
                    timeouts[tid] = timeouts.get(tid, 0) + 1
    plan = load_json(PLAN)
    t2k = {}
    for k, v in (plan or {}).items():
        if v.get('tid'):
            t2k.setdefault(v['tid'], k)
    out = {}
    for tid, n in timeouts.items():
        cur = newest.get(tid) or {}
        if (cur.get('status') or '').upper() == 'PENDING':
            continue                      # 正在重试，等裁决
        k = t2k.get(tid)
        if not k or '_h' in k:
            continue
        out[k] = {'tid': tid, 'status': (cur.get('status') or '').upper(),
                  'timeouts': n, 'msg': (cur.get('error_message') or '')[:140]}
    return out


def ensure_split_timeout(key):
    """给卡在编译超时上的 chunk 建两个 10 块半节点（并登记）。"""
    reg = load_json(REG)
    try:
        kn = int(key.split('_k')[1].rstrip('b'))
    except Exception:
        return False
    if str(kn) in reg:
        return False
    plan = load_json(PLAN)
    tid = (plan.get(key) or {}).get('tid')
    if not tid:
        return False
    try:
        st = g('/theorems/%s' % tid).get('status')
    except Exception:
        st = None
    if st == 'Proved':
        # 重试已经成了（编译超时是平台负载的瞬时现象）—— 不拆。
        log(key, '超时后已自行证过 -> 不拆')
        return False
    halves = make_halves(key, kn)
    if not halves:
        return False
    register(kn, halves, plan, reg, dict(TIMEOUT_SPEC, why='模块编译 300s 超时'))
    log(key, '已拆成两个 10 块半节点（ext6 池，模块体积减半）')
    return True


def wrapper_solution(plain_tid, halves):
    """plain 20 块节点的 wrapper 证明：按半块边界 by_cases，调用两个半节点。

    为什么走 wrapper，而不是让 link 的 sketch 直接 import 半节点：
      * link 的 sketch 已经收了 250 个 import，改它要平台重验整条归约
        （251 个 import 的编译 ~150 s），还多一个「新旧两套 children 并存」的
        过渡窗口；
      * wrapper 只动 chunk 这一个节点，link 的义务口径一个字节都不变。
    半节点的定理就是 plain 定理按半段切分（hlo/hhi 各自 10 块），
    所以 by_cases 之后 exact + omega 直接对上。
    """
    try:
        t = g('/theorems/' + plain_tid)
    except Exception:
        return None
    fs = t.get('formal_statement') or ''
    if 'by sorry' not in fs:
        return None
    # 平台的题面（formal_statement）是 'namespace Richstein2001 / theorem <全名> ... /
    # end Richstein2001'，但 **solution 文件约定顶层定理叫 solution**
    # ——既有 chunk 产物（emit_cover20_tight_ext*.py）就是这么写的。
    # 2026-12-27 实测：沿用全名会被判 WA
    #   'Your proof does not match the target type: Unknown identifier solution'。
    body = re.sub(r'^\s*namespace\s+\S+\s*$', '', fs, flags=re.M)
    body = re.sub(r'^\s*end\s+\S+\s*$', '', body, flags=re.M)
    body = re.sub(r'theorem\s+\S+', 'theorem solution', body, count=1)
    h1, h2 = halves[0], halves[1]
    n1 = (h1.get('name') or '').strip()
    n2 = (h2.get('name') or '').strip()
    if not n1 or not n2:
        return None
    mid = int(h2.get('b0') or 0)
    proof = ('by\n'
             '  intro n hn\n'
             '  rcases Nat.lt_or_ge b %d with h | h\n'
             '  · exact %s b hb (by omega) (by omega) n hn\n'
             '  · exact %s b hb (by omega) (by omega) n hn' % (mid, n1, n2))
    # 平台的 formal_statement **只有定理、没有 import 头**（那是给用户看的
    # 题面），所以 wrapper 必须自己补齐 import：
    #   Mathlib                       -> Finset.Icc / Membership.mem / Nat.lt_or_ge
    #   Definitions.Def_GoldbachSieve -> GoldbachSieve.survivors
    #   两个半节点的 Theorems 模块      -> 被 exact 调用的那两个定理
    # 2026-12-27 实测：漏掉前两个 import 会 CE
    #   'Unknown identifier GoldbachSieve.survivors' +
    #   'Unknown identifier Finset.Icc'。
    imports = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for h in (h1, h2):
        nm = (h.get('name') or '').replace('.', '_')
        if not nm:
            return None
        imports.append('import Theorems.Thm_' + nm)
    return chr(10).join(imports) + chr(10) + body.replace('by sorry', proof)


def submit_wrapper_if_ready(key):
    """两个半节点都证完了 -> 用 wrapper 把 plain 20 块节点证掉。

    plain 节点在 link 的分解树上仍是那个义务节点，把它证掉，link 就少一个
    未证的孩子 —— 不用动 link 的 sketch。
    """
    reg = load_json(REG)
    try:
        kn = int(key.split('_k')[1].rstrip('b'))
    except Exception:
        return False
    ent = reg.get(str(kn)) or {}
    halves = ent.get('halves') or []
    if len(halves) != 2:
        return False
    plan = load_json(PLAN)
    plain_tid = (plan.get(key) or {}).get('tid')
    if not plain_tid:
        return False
    try:
        if g('/theorems/%s' % plain_tid).get('status') == 'Proved':
            return False
    except Exception:
        return False
    for h in halves:
        try:
            if g('/theorems/%s' % h.get('tid')).get('status') != 'Proved':
                return False
        except Exception:
            return False
    # 已经在飞/已接受的，不重复投
    try:
        subs = g('/theorems/%s/submissions?limit=10' % plain_tid).get('submissions') or []
        for s in subs:
            if (s.get('status') in ('ACCEPTED', 'PENDING', 'SKETCH_ACCEPTED')
                    and not s.get('deprecated_at')):
                return False
    except Exception:
        pass
    sol = wrapper_solution(plain_tid, halves)
    if not sol:
        return False
    # 内容指纹写进 explanation：同一份内容 CE 过就别再投（平台不是调试器）。
    import hashlib
    sha = hashlib.sha256(sol.encode('utf-8')).hexdigest()[:8]
    try:
        subs = g('/theorems/%s/submissions?limit=10' % plain_tid).get('submissions') or []
        for s in subs:
            if s.get('status') == 'CE' and ('[sha256:%s]' % sha) in (s.get('explanation') or ''):
                log('%s 的 wrapper 内容没变（sha %s）且上次已 CE -> 不重投' % (key, sha))
                return False
    except Exception:
        pass
    path = os.path.join(WD, 'p2m_wrapper_%s.lean' % key.replace('/', '_'))
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(sol)
        expl = ('Reduction of the 20-block chunk to its two 10-block halves: the block '
                'index is split at the half boundary and each branch applies the '
                'corresponding already-proved half certificate (module size halved, '
                'so the platform 300s module-compilation limit is respected). '
                '[sha256:%s]' % sha)
        sid, status = submit_solution(plain_tid, path, expl)
    except Exception as e:
        log('wrapper 提交失败 %s: %r' % (key, repr(e)[:140]))
        return False
    log(key, 'wrapper 已投 plain 节点 tid=%s sid=%s status=%s' % (plain_tid, sid, status))
    return True


def sweep_wrappers(deadline):
    """登记表里「半节点都证完、plain 节点还没证」的 chunk -> 投 wrapper。

    跟触发源解耦：不管这个 chunk 是因为覆盖洞拆的、还是因为编译超时拆的，
    半节点证完之后 plain 节点都能用 wrapper 收掉。这样 wrapper 这一步
    不依赖「当初是为什么拆的」，任何拆块都能走到收口。
    """
    reg = load_json(REG)
    if not reg:
        return
    plan = load_json(PLAN)
    for kn in sorted(reg, key=lambda x: int(x) if str(x).isdigit() else 0):
        if time.time() > deadline:
            log('时间预算用尽，剩下的下一轮再处理')
            break
        ent = reg.get(kn) or {}
        if len(ent.get('halves') or []) != 2:
            continue
        key = None
        for pk in plan:
            m = re.match(r'^%s_k(\d+)[a-z]?$' % re.escape(GRP), pk)
            if m and int(m.group(1)) == int(kn):
                key = pk
                break
        if not key:
            continue
        try:
            submit_wrapper_if_ready(key)
        except Exception as e:
            log('%s wrapper 失败: %r' % (key, repr(e)[:140]))


def run_timeout_split(deadline):
    """编译超时 -> 拆半；半节点证完 -> 用 wrapper 收掉 plain 节点。

    2026-12-28 改：**先收口、再拆半**，而且收口有**独立的小预算**。
    原来顺序是「先拆半、再收口」：拆半每块 ~50 s，300 s 的子预算几乎全被拆半吃掉，
    等 sweep_wrappers(deadline) 进来时预算已尽 -> 一轮一个 wrapper 都没投
    （实测 grp18 k0734 / k0768 的两个半节点都已 Proved，plain 节点还挂着 ERROR，
    link 因此收不了口）。收口是「半节点 -> plain」的最后一步、优先级最高，
    所以放最前面，并给它自己的预算（默认 120 s）。
    """
    wrap_budget = int(os.environ.get('P2M_WRAPPER_BUDGET', '120'))
    sweep_wrappers(time.time() + wrap_budget)
    hits = scan_timeout_chunks()
    log('卡在编译超时的 chunk: %s' % (sorted(hits) or '无'))
    for key in sorted(hits):
        if time.time() > deadline:
            log('时间预算用尽，剩下的下一轮再处理')
            break
        try:
            ensure_split_timeout(key)
        except Exception as e:
            log('%s 处理失败: %r' % (key, repr(e)[:140]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loop', type=int, default=0, help='常驻轮询间隔秒（0 = 只跑一轮）')
    ap.add_argument('--runs', type=int, default=10)
    a = ap.parse_args()
    budget = int(os.environ.get('P2M_AUTOSPLIT_BUDGET', '900'))
    deadline = time.time() + budget
    while True:
        try:
            holes = failed_hole_chunks(a.runs)
            log('扫描到出洞 chunk: %s' % (sorted(holes) or '无'))
            for key in sorted(holes):
                if time.time() > deadline:
                    log('本轮时间预算 %ds 用尽，剩下的洞下一轮再处理' % budget)
                    break
                ensure_split(key)
        except Exception as e:
            log('轮询出错: %r' % (e,))
        # 编译超时的 chunk -> 拆成两个 10 块半节点（用户 2026-12-27 授权）。
        # 「一次性通过、未超时的 20 块节点不拆」由 scan_timeout_chunks 的口径保证。
        # 这里给一份**独立的**子预算：上面的出洞扫描要抓失败 job 的日志，可能
        # 吃掉大半预算，wrapper 收口不能被它饿死（否则半节点证完了 plain 节点
        # 永远收不掉，link 就卡在那）。
        try:
            sub = int(os.environ.get('P2M_TIMEOUT_SPLIT_BUDGET', '300'))
            run_timeout_split(time.time() + sub)
        except Exception as e:
            log('超时拆块出错: %r' % (e,))
        if not a.loop:
            return 0
        time.sleep(a.loop)


if __name__ == '__main__':
    sys.exit(main())
