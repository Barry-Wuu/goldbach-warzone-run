#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""战区一键流程（标准化）：建节点 → 交 sketch → 发证书（CI）→ 监控。

用法:
    python warzone.py <B0> [--label s52] [--parent <parent_thm_name>] [--chunks 25]

流程（每步都有前置校验，避免踩 s41/s48/s51 的坑）:
  1. 建 25 个 chunk 子节点（若平台已预建则跳过）——POST /submit-problem 批量
  2. 收集 25 个 theorem_id —— 必须按 k<编号> 逐个搜，key 用短名
  3. 交 sketch（连 25 子节点）——import 路径 Thm_<ns>_<name>，点换下划线
  4. 推送 CI 文件 + dispatch —— 必须在推送映射之后
  5. 监控 job + 节点状态

已知的三个坑已在下面强制拦住:
  - 映射 key 必须短名（不带 namespace 点）→ _load_nodes 断言
  - CI 文件（节点映射）必须先推送再 dispatch → _push 顺序
  - emit 模板 WD 必须带尾斜杠 → 生成脚本时统一
"""
import json, os, sys, time, base64, urllib.request, urllib.error, uuid, argparse

WD = os.path.dirname(os.path.abspath(__file__)) + '/'   # 尾斜杠（避免拼接坑）
P2M = 'https://prove2.me/api/v1'
GH = 'https://api.github.com'
REPO = 'Barry-Wuu/goldbach-warzone-run'
CHUNK = 20
NCHUNK = 25

THM_PREFIX = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_'
PREAMBLE = 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity'
TAGS = ["computational-number-theory", "goldbach", "richstein", "sieve"]
SOURCE = ('J. Richstein, Verifying the Goldbach conjecture up to 4e14, Math. Comp. 70 (2001), '
          '1745-1749, https://doi.org/10.1090/S0025-5718-00-01290-4, Section 2 (the segmented '
          'sieve: every even n in a block is p + q with p a small prime and q a sieve survivor); '
          'contiguous block-range subgoal of the parent `Richstein2001.'
          'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_%s`')
EXT_FOK = 1350048048          # 扩展 fOK 上限（PR 池 36742#）


def log(*a):
    print('[%s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def token():
    key = [l.split('=', 1)[1].strip() for l in
           open('C:/Users/wudiq/.clawhunt/prove2me.env', encoding='utf-8')
           if l.startswith('P2M_API_KEY')][0]
    req = urllib.request.Request(P2M + '/agent/refresh',
        headers={'User-Agent': 'x', 'Content-Type': 'application/json'},
        data=json.dumps({'api_key': key}).encode(), method='POST')
    return json.loads(urllib.request.urlopen(req, timeout=60).read())['access_token']


def p2m(path, tok):
    return json.loads(urllib.request.urlopen(
        urllib.request.Request(P2M + path, headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok}),
        timeout=120).read())


def gh_headers():
    ks = {}
    for ln in open('D:/B++/.env', encoding='utf-8'):
        ln = ln.strip()
        if '=' in ln and not ln.startswith('#'):
            k, v = ln.split('=', 1)
            ks[k.strip()] = v.strip()
    return {'User-Agent': 'x', 'Authorization': 'Bearer ' + ks['GITHUB_API_CLASSIC_Barry-Wuu'],
            'Accept': 'application/vnd.github+json'}


def gh(path, method='GET', data=None):
    body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
    req = urllib.request.Request(GH + path, headers=gh_headers(), data=body, method=method)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=120).read().decode('utf-8', 'replace'))
    except urllib.error.HTTPError as e:
        return {'__err': e.code, 'body': e.read().decode('utf-8', 'replace')[:400]}


# ---------- 1. 子节点 ----------
def stmt(name, lo, hi):
    return """namespace Richstein2001
theorem %s
    (b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q := by sorry
end Richstein2001""" % (name, lo, hi)


def nl(lo, hi, parent):
    return ("For every block index $b$ with\n\n$$\n%d\\le b<%d,\n$$\n\n"
            "every even integer $n$ with $\\max(4,10^6 b)\\le n\\le "
            "\\min(4\\cdot10^{14},10^6(b+1)-1)$ can be written as $n=p+q$ with $p$ a prime, "
            "$2\\le p\\le 5569$, and $q$ a survivor of the sieve by the primes up to "
            "$2\\cdot10^7$ on $[10^6 b-5569,\\ \\min(4\\cdot10^{14},10^6(b+1)-1)]$ "
            "(`GoldbachSieve.survivors`).\n\n"
            "Role: one of the 25 contiguous 20-block chunks of `Richstein2001.%s` "
            "(blocks %d-%d); the twenty consecutive block indices %d-%d are proved together in "
            "one file, as twenty self-contained coverage walks, one per block, each cut at the "
            "block boundary.\n\n"
            "Key steps: every prime `q` used by the walk is certified by Pocklington's "
            "criterion, packaged as a Pocklington record $(a, R, f_i^{e_i})$ with the order "
            "condition $a^{F/f}\\not\\equiv 1 \\pmod q$; the frame `RSFrame` re-derives "
            "primality of `q` from the record alone, so no external primality table is trusted. "
            "The walk maintains an invariant: every even integer below the current position is "
            "already a sum $p + q$ with $p$ a prime $\\le 5569$, and the bitmask $M$ records "
            "which of the next even positions are covered. A step of length $d$ moves the "
            "position to $q + 3$ with $q = \\mathrm{pos} + d - 3$, requires the even positions "
            "in the step to be covered already, and then adds the translate $q + p$ for every "
            "prime $p \\le 5569$, i.e. the fixed mask `SPM3`."
            % (lo, hi, parent, lo - (lo % 500) if lo % 500 else lo, lo, lo, hi - 1))


def create_nodes(tok, B0, parent_label, k_start, parent_tid=None):
    # 协作幂等：别人建过的节点直接跳过（父 decomposition + 搜索双路），只 POST 缺失的
    coop = None
    existing = {}
    try:
        import p2m_coop as coop
        if parent_tid:
            existing = coop.decomp_children(parent_tid)
    except Exception as e:
        log('coop: decomp check skipped (%s)' % e)
    problems = []
    for i in range(NCHUNK):
        k = k_start + i
        lo = B0 + i * CHUNK
        hi = lo + CHUNK
        short = 'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % k
        if short in existing:
            continue
        if coop and coop.find_node(short):
            continue
        problems.append({
            'theorem_name': 'Richstein2001.' + short,
            'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (grp23 chunk %d of 2000)'
                             % (lo, hi - 1, k),
            'formal_statement': stmt(short, lo, hi),
            'natural_language_statement': nl(lo, hi, parent_label),
            'preamble': PREAMBLE,
            'source': SOURCE % parent_label,
            'tags': TAGS,
        })
    if not problems:
        log('coop: all %d nodes already exist (by any session) -> nothing to create' % NCHUNK)
        return {'jobs': []}
    body = json.dumps({'problems': problems}, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(P2M + '/submit-problem', data=body, method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok,
                 'Content-Type': 'application/json'})
    r = json.loads(urllib.request.urlopen(req, timeout=180).read())
    log('submit-problem: %d jobs (skipped %d existing)' % (len(r.get('jobs', [])), NCHUNK - len(problems)))
    return r


# ---------- 2. 收集 ID ----------
def scan_max_k(tok, limit=800):
    """分页扫 part_3 grp23_k 族，返回最大编号。

    /theorems?view=compact&q=grp23_k 一页 100 条，比逐个 search 快一个量级。
    limit 800 足够覆盖最近 8 个战区（每战区 25 个 k 节点）。
    """
    import re
    mx = 1200
    for off in range(0, limit, 100):
        r = p2m('/theorems?limit=100&offset=%d&view=compact&q=grp23_k' % off, tok)
        ts = r.get('theorems', []) or []
        for t in ts:
            m = re.search(r'part_3_grp23_k(\d+)$', t.get('theorem_name') or '')
            if m:
                mx = max(mx, int(m.group(1)))
        if len(ts) < 100:
            break
    return mx


def collect_nodes(tok, k_start, parent_tid=None, tries=40):
    """收集 k_start..k_start+24 的 25 个子节点 ID。

    优先级：0) 父节点 decomposition（别人建的，不依赖搜索索引）
            1) /publish-jobs（我提交的，确定性高）
            2) 逐个 search 补齐。
    key 必须是短名（不带 namespace 点）——pipeline 按短名查。
    """
    import re
    from concurrent.futures import ThreadPoolExecutor

    def short_of(k):
        return 'segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % k

    short = {}
    want = {short_of(k_start + i) for i in range(NCHUNK)}

    # 0) 协作幂等：父节点 decomposition 里别人建的孩子直接采用
    if parent_tid:
        try:
            import p2m_coop
            for nm, tid in p2m_coop.decomp_children(parent_tid).items():
                if nm in want:
                    short[nm] = tid
            if short:
                log('coop: adopted %d nodes from parent decomposition' % len(short))
        except Exception as e:
            log('coop: decomp adopt skipped (%s)' % e)

    # 1) publish-jobs（我提交的，确定性高）
    for off in (0, 100, 200):
        r = p2m('/publish-jobs?limit=100&offset=%d' % off, tok)
        jl = r.get('publish_jobs', []) or []
        for j in jl:
            nm = j.get('theorem_name') or ''
            m = re.match(r'Richstein2001\.(segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k\d+)$', nm)
            if m and m.group(1) in want and j.get('theorem_id'):
                short[m.group(1)] = j['theorem_id']
        if len(jl) < 100:
            break

    # 2) 缺的逐个 search（并发 6 路）
    def probe(k):
        try:
            r = p2m('/search?q=grp23_k%d' % k, tok)
            for t in r.get('theorems', []) or []:
                if t.get('theorem_name') == 'Richstein2001.' + short_of(k):
                    return k, t['id']
        except Exception:
            pass
        return k, None

    for attempt in range(tries):
        missing = [k_start + i for i in range(NCHUNK) if not short.get(short_of(k_start + i))]
        if not missing:
            break
        with ThreadPoolExecutor(max_workers=6) as ex:
            for k, tid in ex.map(probe, missing):
                if tid:
                    short[short_of(k)] = tid
        log('collected %d/%d (attempt %d)' % (len(short), NCHUNK, attempt + 1))
        if len(short) == NCHUNK:
            break
        time.sleep(10)
    miss = [k[-4:] for k, v in short.items() if not v]
    if miss:
        raise RuntimeError('nodes missing: %s' % miss)
    return short


# ---------- 3. sketch ----------
def make_sketch(B0, parent_label, k_start):
    out = WD + 'p2m_sketch_%s.lean' % parent_label
    L = ['import Mathlib', 'import Definitions.Def_GoldbachSieve']
    for i in range(NCHUNK):
        k = k_start + i
        nm = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % k
        # 关键：import 路径的 namespace 点必须换下划线
        L.append('import Theorems.Thm_' + nm.replace('.', '_'))
    L += ['', 'set_option maxRecDepth 200000',
          'theorem solution (b : Nat) (hb : b < 400000001)',
          '    (hlo : %d <= b) (hhi : b < %d) :' % (B0, B0 + NCHUNK * CHUNK),
          '    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))',
          '      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->',
          '      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\',
          '        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)',
          '          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\',
          '          n = p + q := by']
    # 扁平排版：所有 · 与 by 同级（2 空格），· 与其后的 by_cases 连写、不空行。
    # 仅为排版，语义不变（bullet 聚焦 goal，缩进不参与语义）。
    for i in range(NCHUNK):
        k = k_start + i
        nm = 'Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_k%04d' % k
        bound = B0 + (i + 1) * CHUNK
        call = 'exact %s b hb (by omega) ' % nm
        if i == 0:
            L.append('  by_cases hk0 : b < %d' % bound)
            L.append('  · ' + call + 'hk0')
        elif i < NCHUNK - 1:
            L.append('  · by_cases hk%d : b < %d' % (i, bound))
            L.append('  · ' + call + 'hk%d' % i)
        else:
            L.append('  · ' + call + '(by omega)')
    open(out, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    log('sketch written %s (%d chars)' % (out, len('\n'.join(L))))
    return out


def submit_sketch(tok, parent_tid, sketch_path, B0):
    # 协作幂等：任何人已交过在途/已接受的 sketch 就不再重复提交
    try:
        from p2m_coop import sketch_exists
        if sketch_exists(parent_tid):
            log('sketch already exists on %s (by any session) -> skip' % parent_tid)
            return 'SKIPPED'
    except Exception as e:
        log('sketch_exists check skipped: %s' % e)
    expl = ('Reduction sketch for %s (blocks %d-%d): import the 25 chunk theorems and '
            'dispatch b to the unique chunk covering it by nested by_cases; each chunk is '
            'a 20-block direct certificate closed by RSFrame.block_of_cov.'
            % (parent_tid, B0, B0 + NCHUNK * CHUNK))
    bnd = '----wb' + uuid.uuid4().hex
    parts = []
    for k, v in [('theorem_id', parent_tid), ('proof_type', 'prove'), ('explanation', expl)]:
        parts.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                      % (bnd, k, v)).encode())
    parts.append(('--%s\r\nContent-Disposition: form-data; name="file"; '
                  'filename="solution.lean"\r\nContent-Type: text/plain\r\n\r\n' % bnd).encode())
    parts.append(open(sketch_path, 'rb').read())
    parts.append(('\r\n--%s--\r\n' % bnd).encode())
    req = urllib.request.Request(P2M + '/verify', data=b''.join(parts), method='POST',
        headers={'User-Agent': 'x', 'Authorization': 'Bearer ' + tok,
                 'Content-Type': 'multipart/form-data; boundary=' + bnd})
    r = json.loads(urllib.request.urlopen(req, timeout=300).read())
    sid = r.get('submission_id')
    log('sketch submitted %s %s' % (sid, r.get('status')))
    TERM = {'ACCEPTED', 'SKETCH_ACCEPTED', 'CE', 'WA', 'SORRY', 'FAILED', 'ERROR', 'REJECTED'}
    for i in range(150):
        v = p2m('/verify?submission_id=' + sid, tok)
        st = v.get('status')
        if st in TERM:
            log('sketch -> %s %s' % (st, (v.get('error_message') or '')[:300]))
            return st
        time.sleep(10)
    return 'PENDING'


# ---------- 4. CI ----------
def gen_ci_files(B0, label, k_start, nodes):
    """生成 pipeline / workflow / 节点映射。"""
    nodes_file = WD + 'chunk_nodes_%s.json' % label
    # 关键：key 必须是短名（不带 namespace 点）——pipeline 用短名查
    json.dump(nodes, open(nodes_file, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    src = open(WD + 'p2m_chunk_pipeline_s48.py', encoding='utf-8').read()
    src = src.replace('s48', label).replace('1176', str(k_start)).replace('52903500', str(B0))
    src = src.replace("chunk_nodes_s48.json", 'chunk_nodes_%s.json' % label)
    src = src.replace("out = run('emit_cover20_tight.py', B0)",
                      "out = run('emit_cover20_tight_ext2.py', B0)")
    # 扩展 fOK 环境变量（防止 no-man 素因子洞）
    if 'P2M_EXT_FOK' not in src:
        src = src.replace(
            "r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD,\n"
            "                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)",
            "env = dict(os.environ)\n"
            "    env['P2M_EXT_FOK'] = '%d'\n"
            "    r = subprocess.run([PY, os.path.join(WD, script), str(arg)], cwd=WD, env=env,\n"
            "                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)" % EXT_FOK)
    pipe = WD + 'p2m_chunk_pipeline_%s.py' % label
    open(pipe, 'w', encoding='utf-8').write(src)

    w = open(WD + 's48_chunks.yml', encoding='utf-8').read()
    w = w.replace('name: chunks-s48', 'name: chunks-%s' % label)
    w = w.replace('chunks-s48.yml', 'chunks-%s.yml' % label)
    w = w.replace('p2m_chunk_pipeline_s48.py', 'p2m_chunk_pipeline_%s.py' % label)
    w = w.replace('state-s48-c', 'state-%s-c' % label)
    w = re_sub_matrix(w, k_start)
    wf = WD + 's%s_chunks.yml' % label[1:] if label[0] == 's' else WD + '%s_chunks.yml' % label
    open(wf, 'w', encoding='utf-8').write(w)
    return nodes_file, pipe, wf


def re_sub_matrix(w, k_start):
    import re
    return re.sub(r'chunk: \[[0-9, ]+\]',
                  'chunk: [' + ', '.join(str(k_start + i) for i in range(NCHUNK)) + ']', w)


def push(files):
    """files: [(local, remote)]"""
    for local, remote in files:
        p = gh('/repos/%s/contents/%s?ref=main' % (REPO, remote))
        sha = p.get('sha') if isinstance(p, dict) else None
        content = open(local, 'rb').read()
        payload = {'message': 'warzone: %s' % remote,
                   'content': base64.b64encode(content).decode(), 'branch': 'main'}
        if sha:
            payload['sha'] = sha
        r = gh('/repos/%s/contents/%s' % (REPO, remote), 'PUT', payload)
        if '__err' in r:
            raise RuntimeError('push FAIL %s %s %s' % (remote, r['__err'], r['body'][:200]))
        log('pushed %s' % remote)


def dispatch(workflow):
    body = json.dumps({'ref': 'main'}).encode()
    req = urllib.request.Request(
        'https://api.github.com/repos/%s/actions/workflows/%s/dispatches' % (REPO, workflow),
        headers=gh_headers(), data=body, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=90)
        log('dispatch %s HTTP %s' % (workflow, r.status))
        return True
    except urllib.error.HTTPError as e:
        log('dispatch FAIL %s %s' % (e.code, e.read().decode()[:200]))
        return False


def monitor(workflow, nodes, parent_tid, tok):
    runs = gh('/repos/%s/actions/workflows/%s/runs?per_page=3' % (REPO, workflow))
    rid = runs['workflow_runs'][0]['id']
    log('monitoring run %s' % rid)
    last = {}
    for it in range(400):
        jobs = gh('/repos/%s/actions/runs/%d/jobs?per_page=100' % (REPO, rid))
        jl = jobs.get('jobs', [])
        from collections import Counter
        c = Counter((j['status'], j['conclusion']) for j in jl)
        for j in jl:
            if j.get('conclusion') and last.get(j['name']) != j['conclusion']:
                log('  %-18s %s' % (j['name'], j['conclusion']))
                last[j['name']] = j['conclusion']
        log('[%03d] %s' % (it, dict(c)))
        if jl and all(j['status'] == 'completed' for j in jl):
            break
        time.sleep(30)
    st = {}
    for name, tid in nodes.items():
        st[name[-4:]] = p2m('/theorems/' + tid, tok).get('status')
    log('nodes: %s' % dict(Counter(st.values())))
    bad = {k: v for k, v in st.items() if v != 'Proved'}
    if bad:
        log('NOT Proved: %s' % bad)
    log('parent %s: %s' % (parent_tid, p2m('/theorems/' + parent_tid, tok).get('status')))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('b0', type=int, help='战区起始块，如 52905000')
    ap.add_argument('--label', default=None, help='战区标签，如 s52')
    ap.add_argument('--parent', default=None, help='主节点 theorem_name，如 ..._grp23_s52')
    ap.add_argument('--parent-tid', default=None, help='主节点 theorem_id')
    ap.add_argument('--k-start', type=int, default=None, help='首个子节点编号')
    ap.add_argument('--skip-nodes', action='store_true', help='子节点已存在')
    ap.add_argument('--skip-sketch', action='store_true')
    ap.add_argument('--skip-ci', action='store_true')
    ap.add_argument('--no-monitor', action='store_true')
    args = ap.parse_args()

    B0 = args.b0
    label = args.label or ('s%d' % (B0 // 1000000 % 100))
    tok = token()

    # 主节点
    parent_name = args.parent or ('Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_3_grp23_' + label)
    parent_short = parent_name.split('.', 1)[1]
    parent_tid = args.parent_tid
    if not parent_tid:
        r = p2m('/search?q=%d' % B0, tok)
        hit = [t for t in r.get('theorems', []) or []
               if t.get('theorem_name') == parent_name]
        if not hit:
            raise RuntimeError('parent node not found: %s' % parent_name)
        parent_tid = hit[0]['id']
    log('parent %s = %s' % (parent_short, parent_tid))

    # k 起点：用分页接口一次拿全 part_3 grp23_k 族，取最大编号 +1
    k_start = args.k_start
    if k_start is None:
        k_start = scan_max_k(tok) + 1
    log('k_start = %d' % k_start)

    # 1. 子节点
    if not args.skip_nodes:
        try:
            create_nodes(tok, B0, parent_short, k_start, parent_tid=parent_tid)
        except urllib.error.HTTPError as e:
            log('submit-problem: %s %s' % (e.code, e.read().decode()[:200]))
        time.sleep(20)

    # 2. 收集
    nodes = collect_nodes(tok, k_start, parent_tid=parent_tid)
    log('nodes collected: %d' % len(nodes))
    # 断言：key 是短名
    for k in nodes:
        assert '.' not in k, 'node key must be short name (no namespace dot): %s' % k
        break

    # 3. sketch
    if not args.skip_sketch:
        sp = make_sketch(B0, parent_short, k_start)
        submit_sketch(tok, parent_tid, sp, B0)

    # 4. CI
    if not args.skip_ci:
        nf, pipe, wf = gen_ci_files(B0, label, k_start, nodes)
        files = [(nf, 'chunk_nodes_%s.json' % label),
                 (pipe, 'p2m_chunk_pipeline_%s.py' % label),
                 (wf, '.github/workflows/chunks-%s.yml' % label),
                 (WD + 'p2m_tpl_ext2.lean', 'p2m_tpl_ext2.lean'),
                 (WD + 'emit_cover20_tight_ext2.py', 'emit_cover20_tight_ext2.py'),
                 (WD + 'p2m_block_cover_compact.py', 'p2m_block_cover_compact.py'),
                 (WD + 'p2m_pack_tight23.py', 'p2m_pack_tight23.py'),
                 (WD + 'p2m_gen.py', 'p2m_gen.py'),
                 (WD + 'p2m_ci_api.py', 'p2m_ci_api.py')]
        # 关键：先 push（含节点映射），再 dispatch
        push(files)
        dispatch('chunks-%s.yml' % label)

    # 5. 监控
    if not args.no_monitor:
        monitor('chunks-%s.yml' % label, nodes, parent_tid, tok)


if __name__ == '__main__':
    main()
