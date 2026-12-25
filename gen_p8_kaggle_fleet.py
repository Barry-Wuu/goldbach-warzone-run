#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 part_8 某 grp 的 Kaggle 分片 worker notebook + kernel-metadata（按账号实际并发能力分片）。

2026-12-23 改造「有多少核就用上多少核」：并发上限从 kaggle_fleet/account_caps.json 读，
  - 每个账号领 cap[owner] 个分片（= 该账号同时可跑的 batch CPU 会话数 × 4 核）；
  - 实测 wubarry=5（20 核）、barrywuqq0=1（4 核）、barrywuqq1=1（4 核）→ 7 分片 28 核 Kaggle，
    + GH 20 核 = 48 核；账号成熟后用 p2m_kaggle_probe.py --write 重测即可自动扩容；
  - KAGGLE_NSHARD=sum(caps)，KAGGLE_SHARD=全局 0..NSHARD-1，无重叠覆盖全部 chunk；
  - slug = <owner>/p8-<grp>-cert-worker-s<全局分片>o<cap[owner]>（wubarry 仍为 o5，兼容旧会话）。

原 20 核版说明：

基于 kaggle_worker_grp05.ipynb 模板改造（与 gen_grp22_kaggle_fleet.py 同套路）：
  - PLAN -> chunk_plan_<grp>_p8.json
  - 守卫 -> <grp>_open_links_p8.json / block_index_<grp>_p8.json
  - 档位 -> ext6（fOK 15425888400 / RSFrame_lib / RUN5 压缩，与 CI chunk job 一致）
  - P2M key 内嵌（私有 notebook；Kaggle 账号无 Secret，CLI 也建不了）
  - KAGGLE_NSHARD=5，shard 0..4；生成物在 kaggle_fleet/ 下被 .gitignore 忽略

用法：
  P2M_API_KEY=... python3 gen_p8_kaggle_fleet.py --grp grp01 [--nshard 5] [--workers 4]
"""
import argparse, json, os

WD = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WD, 'kaggle_fleet')
CAPS_FILE = os.path.join(OUT, 'account_caps.json')
# 账号顺序固定；每账号分片数从 account_caps.json 读（= 该账号并发会话上限）
ACCOUNTS = ('wubarry', 'barrywuqq0', 'barrywuqq1')
CAPS = {'wubarry': 5, 'barrywuqq0': 1, 'barrywuqq1': 1}

def load_caps():
    global CAPS
    if os.path.exists(CAPS_FILE):
        d = json.load(open(CAPS_FILE, encoding='utf-8'))
        CAPS = {a: int(d.get('accounts', {}).get(a, CAPS.get(a, 0))) for a in ACCOUNTS}
    return CAPS

# 展开全局 shard -> (owner, cap)：如 wubarry 0..4(o5), barrywuqq0 5(o1), barrywuqq1 6(o1)
def shard_map():
    out = []
    s = 0
    for a in ACCOUNTS:
        for _ in range(CAPS.get(a, 0)):
            out.append((s, a, CAPS[a]))
            s += 1
    return out

def owner_of(shard):
    m = shard_map()
    return m[shard][1] if shard < len(m) else ACCOUNTS[-1]
P2M_KEY = (os.environ.get('P2M_API_KEY') or '').strip()
if not P2M_KEY:
    raise SystemExit('P2M_API_KEY 未设置：不要把 key 硬编码进仓库')

FILES = [
    'p2m_ci_api.py', 'p2m_chunk_pipeline_fast.py', 'p2m_block_cover_fast.py',
    'p2m_pack_tight23.py', 'p2m_gen.py', 'p2m_gen_fast.py', 'p2m_fastfactor.py',
    'emit_cover20_tight_ext2.py', 'emit_cover20_tight_ext3.py',
    'emit_cover20_tight_ext4.py', 'emit_cover20_tight_ext5.py',
    'emit_cover20_tight_ext6.py', 'emit_cover20_tight_ext7.py',
    # emit_cover20_tight_idx.py 是 ext2..ext6 的公共依赖（它们用 runpy 调它）。
    # 2026-12-25 实测：漏了它，worker 会**算完 224 秒证书之后**才崩，一个证明都没交，
    # 7 个内核（28 核）空转 4.5 小时零产出。emit_cover20_tight.py 是 ext1 基座，一并带上。
    'emit_cover20_tight_idx.py', 'emit_cover20_tight.py',
    'verify_sol.py', 'p2m_block_search.py',
    'p2m_tpl_ext2.lean', 'p2m_tpl_ext3.lean', 'p2m_tpl_ext4.lean',
    'p2m_tpl_ext5.lean', 'p2m_tpl_ext6.lean', 'p2m_tpl_ext7.lean',
    # 下面两项按 grp 填（block_index 为可选，见 OPTIONAL）
    '@@PLAN@@', '@@LINKS@@',
]

CELL1 = '''# ===== 1. 拉取必要脚本（只拉源码，不 clone 大仓库）=====
import os, sys, json, base64, urllib.request, urllib.error, time

WD = '/kaggle/working/wz'
os.makedirs(WD, exist_ok=True)
os.chdir(WD)
sys.path.insert(0, WD)

REPO = 'https://raw.githubusercontent.com/Barry-Wuu/goldbach-warzone-run/main'
API = 'https://api.github.com/repos/Barry-Wuu/goldbach-warzone-run/contents/'
FILES = %s

# 可选：区块索引文件；缺失时守卫自动降级，不阻塞开跑。
OPTIONAL = [%s]

def _get(url, timeout=60):
    req = urllib.request.Request(url, headers={'User-Agent': 'wz-worker'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def fetch_api(name):
    """raw 404 / 缓存滞后时的兜底：GitHub contents API（公开仓库免鉴权）。"""
    d = json.loads(_get(API + name).decode('utf-8'))
    return base64.b64decode(d['content'])

# 计划文件（chunk_plan_*）可能在 worker 启动之后才由 bootstrap 提交入库。
# 2026-12-23 grp04 就是这样：5 个内核全在第 1 个 cell 404 崩掉，20 核空转 3 小时。
# 所以一直重试到 deadline：plan 给 45 分钟，其余脚本 10 分钟。
def fetch(name, required=True, deadline=600):
    last = None
    end = time.time() + deadline  # deadline 是相对秒数，必须转成绝对时间戳
    while time.time() < end:
        for get in (lambda n: _get(REPO + '/' + n), lambda n: fetch_api(n)):
            try:
                data = get(name)
                with open(name, 'wb') as f:
                    f.write(data)
                return name, len(data)
            except Exception as e:
                last = e
        print('%%-34s not ready (%%s), retry in 20s' %% (name, str(last)[:60]))
        time.sleep(20)
    if not required:
        print('%%-34s optional, skip (%%s)' %% (name, str(last)[:60]))
        return name, 0
    raise RuntimeError('fetch %%s failed after deadline: %%r' %% (name, last))

for n in FILES:
    dl = 45 * 60 if n.startswith('chunk_plan') else 10 * 60
    print('%%-34s %%d bytes' %% fetch(n, deadline=dl))
for n in OPTIONAL:
    fetch(n, required=False)

# 自检：plan 必须是 2000 个 chunk，否则直接失败（别让 worker 空跑）
_pn = [f for f in FILES if f.startswith('chunk_plan')][0]
_plan = json.load(open(_pn))
assert len([k for k in _plan if not k.startswith('__')]) == 2000, 'chunk plan 不是 2000 条'
# 依赖自检：缺文件要在开跑前就炸，别等算完几百秒证书才崩。
# 2026-12-25 实测教训：worker 缺 emit_cover20_tight_idx.py，
# ext6 的 runpy 调用 FileNotFoundError -> 7 个内核静默空转 4.5 小时零产出。
_DEP = (['emit_cover20_tight.py', 'emit_cover20_tight_idx.py']
        + ['emit_cover20_tight_ext' + str(i) + '.py' for i in range(2, 8)]
        + ['p2m_tpl_ext' + str(i) + '.lean' for i in range(2, 8)])
_miss = [n for n in _DEP if not os.path.exists(os.path.join(WD, n))]
assert not _miss, '缺少模板/emit 文件: ' + repr(_miss)
print('all files ready in', WD, '| plan =', _pn, '| dep ok', len(_DEP))
'''

tpl = json.load(open(os.path.join(WD, 'kaggle_worker_grp05.ipynb')))


def build(grp, shard, nshard, out_dir, slug_prefix, title_prefix, base, owner='wubarry', cap=5,
          tag='p8', parent_tid=''):
    nb = json.loads(json.dumps(tpl))
    cells = nb['cells']
    plan = 'chunk_plan_%s_%s.json' % (grp, tag)
    links = '%s_open_links_%s.json' % (grp, tag)
    index = 'block_index_%s_%s.json' % (grp, tag)
    files = [f.replace('@@PLAN@@', plan).replace('@@LINKS@@', links)
             .replace('@@INDEX@@', index) for f in FILES]

    cells[0]['source'] = [
        "# Kaggle 云端证书工人 · %s %s（Richstein 分段筛 Goldbach）\n" % (tag, grp),
        "\n",
        "> 目标：按各账号实际并发能力分片（%d 分片 × 4 核），算 %s %s 的 2000 个 chunk（base=%d）。\n" % (nshard, tag, grp, base),
        "> 与 GH Actions 20 路并行；chunk 全 Proved 后归约 link → 父节点。\n",
        "> 由 CI workflow `kaggle-p8-fleet.yml` 负责 push 拉起本会话。\n",
    ]
    cells[1]['source'] = (CELL1 % (repr(files), repr(index))).splitlines(keepends=True)
    cells[2]['source'] = [
        "# ===== 2. 读取 P2M_API_KEY（Kaggle Secrets 优先，内嵌兜底）=====\n",
        "import os\n",
        "EMBEDDED_KEY = %r\n" % P2M_KEY,
        "try:\n",
        "    from kaggle_secrets import UserSecretsClient\n",
        "    KEY = UserSecretsClient().get_secret('P2M_API_KEY')\n",
        "except Exception:\n",
        "    KEY = ''\n",
        "if not KEY:\n",
        "    KEY = EMBEDDED_KEY\n",
        "if not KEY:\n",
        "    raise RuntimeError('未找到 P2M_API_KEY')\n",
        "os.environ['P2M_API_KEY'] = KEY\n",
        "print('P2M_API_KEY loaded, len =', len(KEY))\n",
    ]
    c3 = ''.join(cells[3]['source'])
    c3 = c3.replace("os.environ.get('KAGGLE_N', '4')", "'%d'" % 4)
    c3 = c3.replace("os.environ.get('KAGGLE_SHARD', '0')", "'%d'" % shard)
    c3 = c3.replace("os.environ.get('KAGGLE_NSHARD', '1')", "'%d'" % nshard)
    c3 = c3.replace("os.environ.get('SCAN_INTERVAL', '90')", "'240'")
    cells[3]['source'] = c3.splitlines(keepends=True)
    c4 = ''.join(cells[4]['source'])
    c4 = c4.replace("PLAN = 'chunk_plan_grp05.json'", "PLAN = '%s'" % plan)
    # 降扫描风暴：只查未提交/未完成的 key（不再每轮全量 400 请求），并发 16->6；
    # 多会话错峰启动。否则 5 会话 × 400 条 / 90s 会把平台打到限流，拖慢 GH 线。
    c4 = c4.replace(
        "        with TPE(16) as ex:\n"
        "            stats = list(ex.map(lambda k: node_status(_pi[k]['tid']), keys))\n"
        "        added = 0\n"
        "        for k, st in zip(keys, stats):",
        "        with _lock:\n"
        "            pend = [k for k in keys if k not in _submitted and k not in _done\n"
        "                    and k not in _inflight]\n"
        "        with TPE(6) as ex:\n"
        "            stats = list(ex.map(lambda k: node_status(_pi[k]['tid']), pend))\n"
        "        added = 0\n"
        "        for k, st in zip(pend, stats):")
    # 2026-12-25 修（fleet 零产出根因）：fleet 必须**倒着**做，且只抢真正空着的 chunk。
    # 实测：fleet 与 GH 线抢同一条队列（都从 k0001 往前推），但 fleet 算一张证书要 250 秒、
    # GH 线 20 路只要 85 秒 —— fleet 每次算完回头一看节点已被证掉
    # （'node proved by another session mid-flight -> done'），28 核全程零产出。
    #   1) key 改成 b0 降序：fleet 从 s08 尾部往回做，与 GH 线迎面错开，
    #      只在中间一个 link 附近交汇，重复劳动从 2000 块降到几十块。
    #   2) 只接 'Open'：'PENDING' 说明别的 worker 已在飞，别抢。
    #   3) 扫描把已在队列/在跑的 key 也排除：稳态下几乎不发请求，
    #      不再拿平台 8~10 req/s 的额度去换零信息。
    c4 = c4.replace(
        "_all_keys = sorted(_pi, key=lambda k: _pi[k]['b0'])",
        "_all_keys = sorted(_pi, key=lambda k: -_pi[k]['b0'])")
    c4 = c4.replace(
        "        for k, st in zip(pend, stats):\n"
        "            if st == 'Proved':\n"
        "                with _lock:\n"
        "                    _done.add(k)\n"
        "                continue\n",
        "        for k, st in zip(pend, stats):\n"
        "            if st == 'Proved':\n"
        "                with _lock:\n"
        "                    _done.add(k)\n"
        "                continue\n"
        "            if st == 'PENDING':\n"
        "                continue\n")
    c4 = c4.replace(
        "threading.Thread(target=scan_loop, daemon=True).start()",
        "time.sleep(KAGGLE_SHARD * 8 + 3)\nthreading.Thread(target=scan_loop, daemon=True).start()")
    c4 = c4.replace("P2M_GUARD_LINKS='grp05_open_links.json'",
                    "P2M_GUARD_LINKS='%s', P2M_DEF_FOK='15425888400', "
                    "P2M_DEF_EMIT='emit_cover20_tight_ext6.py', "
                    "P2M_DEF_IMPORT_FW='RSFrame_lib', P2M_RUN5='1'" % links)
    c4 = c4.replace("P2M_BLOCK_INDEX='block_index_grp05.json'",
                    "P2M_BLOCK_INDEX='%s'" % index)
    # 连续失败熔断：chunk 一直跑不通时（缺模板、证书算不出等），别把 28 核无限重试下去。
    # 2026-12-25 实测：worker 缺 emit_cover20_tight_idx.py，每个 chunk 算完 224 秒证书
    # 才崩，一个证明都没交，7 个内核空转 4.5 小时 —— 必须让它**大声失败**而不是静默烧核。
    c4 = c4.replace(
        "def worker():",
        "MAX_CONSEC_FAIL = 5\n_consec_fail = [0]\n\n\ndef worker():")
    c4 = c4.replace(
        "            k, rc, ok, tail = run_chunk(key)\n",
        "            k, rc, ok, tail = run_chunk(key)\n"
        "            if not ok or rc != 0:\n"
        "                _consec_fail[0] += 1\n"
        "                log('CONSEC-FAIL ' + str(int(str(k).split('_k')[-1])) + ' 连续失败 ' + str(_consec_fail[0]) + ' 次 -> ' + tail[:80])\n"
        "                if _consec_fail[0] >= MAX_CONSEC_FAIL:\n"
        "                    log('连续失败达上限，停止内核（避免空转烧核）')\n"
        "                    _stop.set()\n"
        "                    break\n"
        "            else:\n"
        "                _consec_fail[0] = 0\n")
    # 父节点一旦 Proved（本 grp 收官），worker 自停，释放 Kaggle 的 5 个 batch CPU 会话名额。
    # 2026-12-23 实测：grp01 的 worker 收官后仍 RUNNING 11h，把名额占满，下一个 grp 的 push 被拒。
    if not parent_tid:
        # 按 tag 找对应 part 的父节点表（p11 -> part11_grp_parents.json）。
        # 原来写死 part8_grp_parents.json：p11 的 worker 会盯着 p8 的 grp04 父节点
        # （早已 Proved），「父证自停」机制形同虚设 —— worker 一直 RUNNING 占着
        # Kaggle 名额，等下一 grp 推 worker 时撞上限。
        cand = []
        if tag[1:].isdigit():
            cand.append('part%s_grp_parents.json' % tag[1:])
        cand.append('part8_grp_parents.json')
        for _f in cand:
            try:
                _parents = json.load(open(os.path.join(WD, _f)))
                parent_tid = _parents.get(grp, {}).get('tid', '')
                if parent_tid:
                    break
            except Exception:
                continue
    _pl = ("keys = [k for k in _all_keys if (sum(ord(c) for c in k) % KAGGLE_NSHARD) == KAGGLE_SHARD]")
    c4 = c4.replace(
        _pl,
        _pl + "\n" + "PARENT_TID = " + repr(parent_tid))
    c4 = c4.replace(
        "def scan_loop():\n    while not _stop.is_set():\n        if time.time() - _t0 > TIME_BUDGET:\n            _stop.set()\n            return\n",
        "def scan_loop():\n    while not _stop.is_set():\n        if time.time() - _t0 > TIME_BUDGET:\n            _stop.set()\n            return\n"
        "        if PARENT_TID:\n            try:\n                import p2m_ci_api as A\n                if A.g('/theorems/' + PARENT_TID).get('status') == 'Proved':\n                    log('parent proved -> stop worker to release Kaggle session')\n                    _stop.set()\n                    return\n            except Exception:\n                pass\n")
    cells[4]['source'] = c4.splitlines(keepends=True)

    os.makedirs(out_dir, exist_ok=True)
    json.dump(nb, open(os.path.join(out_dir, 'worker.ipynb'), 'w'),
              ensure_ascii=False, indent=1)
    meta = {
        "id": "%s/%s-s%do%d" % (owner, slug_prefix, shard, cap),
        "title": "%s s%do%d" % (title_prefix, shard, cap),
        "code_file": "worker.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": True,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    json.dump(meta, open(os.path.join(out_dir, 'kernel-metadata.json'), 'w'),
              ensure_ascii=False, indent=1)


def main():
    global ACCOUNTS
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--nshard', type=int, default=0, help='0=按 account_caps.json 自动')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--out', default='')
    ap.add_argument('--tag', default='p8', help='文件/slug 标签，如 p8 / p6')
    ap.add_argument('--parents', default='', help='parents json（默认 part<tag数>_grp_parents.json / part8）')
    ap.add_argument('--accounts', default=','.join(ACCOUNTS))
    args = ap.parse_args()
    ACCOUNTS = tuple(a.strip() for a in args.accounts.split(',') if a.strip())
    load_caps()
    smap = shard_map()
    if args.nshard:
        smap = smap[:args.nshard]
    nshard = len(smap)
    grp = args.grp
    tag = args.tag
    parents_file = args.parents or (
        'part8_grp_parents.json' if tag == 'p8' else 'part%s_grp_parents.json' % tag[1:])
    try:
        _parents = json.load(open(os.path.join(WD, parents_file), encoding='utf-8'))
    except Exception:
        _parents = {}
    n = int(grp[3:])
    base = int(_parents.get(grp, {}).get('base') or (57000000 + (n - 1) * 40000))
    parent_tid = _parents.get(grp, {}).get('tid', '')
    slug_prefix = '%s-%s-cert-worker' % (tag, grp)
    title_prefix = '%s %s cert worker' % (tag, grp)
    manifest = []
    for i, own, cap in smap:
        d = args.out or os.path.join(OUT, '%s_%s_shard%dof%d' % (tag, grp, i, nshard))
        build(grp, i, nshard, d, slug_prefix, title_prefix, base, owner=own, cap=cap,
              tag=tag, parent_tid=parent_tid)
        slug = '%s/%s-s%do%d' % (own, slug_prefix, i, cap)
        manifest.append({'shard': i, 'owner': own, 'cap': cap, 'slug': slug,
                         'dir': os.path.relpath(d, WD)})
        print('built', d, '->', slug)
    mf = os.path.join(OUT, '%s_%s_manifest.json' % (tag, grp))
    os.makedirs(OUT, exist_ok=True)
    json.dump({'grp': grp, 'tag': tag, 'nshard': nshard, 'workers': args.workers,
               'accounts': list(ACCOUNTS), 'caps': CAPS, 'shards': manifest},
              open(mf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('manifest', mf)
    print('P2M key injected len =', len(P2M_KEY), '(not printed)')
    print('caps =', CAPS, 'nshard =', nshard, 'kaggle_cores =', nshard * 4)


if __name__ == '__main__':
    main()
