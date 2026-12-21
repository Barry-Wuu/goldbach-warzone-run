#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""冒烟测试：blockOK 只传块号 b（内部派生 start=b*1e6 / pos0=start-8192 /
fin=start+1e6 / pe=start+peOff），inv_init 两个算术侧条件由 blockOK_cov 内部
by omega 符号证。

验证点（Lean 侧唯一新风险）：omega 能否对**变量 b** 证
  (b*1000000 - 8192) % 2 = 0   和   b*1000000 - 8192 <= b*1000000。
单块、裸 hex Me（run5 已单独在平台验过，这里隔离变量）。

用法: python3 p2m_smoke_b0.py [--block 52280000]
"""
import argparse, json, os, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post, submit_solution

ap = argparse.ArgumentParser()
ap.add_argument('--block', type=int, default=52280000)
a = ap.parse_args()
B = a.block

blk = json.load(open(os.path.join(WD, 'p2m_block_%d_packed.json' % B), encoding='utf-8'))
start, end, pe, pos0 = blk['start'], blk['end'], blk['pe'], blk['pos0']
me, fuel = blk['finalM'], blk['fuel']
b0 = start // 1000000
peOff = pe - start
assert start == b0 * 1000000 and start - pos0 == 8192 and end - start == 1000000
print('smoke: b=%d peOff=%d fuel=%d me=%d位hex' % (b0, peOff, fuel, len(me) - 2))

# 完整 Goldbach 命题（与 chunk 节点同形态）：b 限定在单块 [b0, b0+1)，
# 冒烟 = CI 真实提交的全链路彩排（block_of_cov + RSData.cov1 + solution）。
STMT = """(b : Nat) (hb : b < 400000001)
    (hlo : %d <= b) (hhi : b < %d) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\\
          n = p + q""" % (b0, b0 + 1)

sol = '\n'.join([
    'import Definitions.Def_RSFrame_lib',
    '',
    'namespace RSData',
    'def blockOK (b peOff Me fuel : Nat) (d : List Nat) : Bool :=',
    '  RSFrame.seg (b * 1000000) (b * 1000000 + peOff) Me (b * 1000000 - 8192) 0 d fuel &&',
    '    RSFrame.finOK (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me',
    '',
    'theorem blockOK_cov (b peOff Me fuel : Nat) (d : List Nat)',
    '    (h : blockOK b peOff Me fuel d = true) :',
    '    ∀ n, b * 1000000 ≤ n → n < b * 1000000 + 1000000 → n % 2 = 0 → RSFrame.Cov n := by',
    '  simp only [blockOK, Bool.and_eq_true] at h',
    '  have hI : RSFrame.Inv (b * 1000000) (b * 1000000 - 8192) 0 :=',
    '    RSFrame.inv_init _ _ (by omega) (by omega)',
    '  exact RSFrame.fin_sound (b * 1000000) (b * 1000000 + 1000000) (b * 1000000 + peOff) Me h.2',
    '    (RSFrame.seg_sound (b * 1000000) (b * 1000000 + peOff) Me fuel (b * 1000000 - 8192) 0 d h.1 hI)',
    '',
    'def D0 : List Nat := [%s]' % ','.join('0x' + c for c in blk['chunks']),
    '',
    'theorem B0 : blockOK %d %d %s %d D0 = true := by decide +kernel' % (b0, peOff, me, fuel),
    '',
    'theorem cov1 : ∀ n, %d ≤ n → n < %d → n %% 2 = 0 → RSFrame.Cov n := by' % (start, end),
    '  intro n hn1 hn2 hn3',
    '  exact blockOK_cov _ _ _ _ _ B0 n (by omega) (by omega) hn3',
    '',
    'end RSData',
    '',
    'theorem solution %s := by' % STMT,
    '  exact RSFrame.block_of_cov %d %d RSData.cov1 b hb hlo hhi' % (b0, b0 + 1),
    '',
])
# 命题自检：/\ 必须后跟真实换行（Python 续行会把命题拼成一行 -> CE）
assert 'Nat.Prime) p /' + chr(92) + chr(10) in sol, 'statement /\\ broken'
assert '20000000) q /' + chr(92) + chr(10) in sol, 'statement /\\ broken'

prob = {
    'theorem_name': 'Richstein2001.smoke_b0_v4',
    'theorem_title': 'Smoke: blockOK takes block index b, derives start/pos0/fin/pe internally',
    'formal_statement': 'namespace Richstein2001\ntheorem smoke_b0_v4 %s := by sorry\nend Richstein2001' % STMT,
    'natural_language_statement': (
        'Smoke test of the proof-body layout: blockOK takes the block index b and derives '
        'start = b*10^6, pos0 = start-8192, fin = start+10^6, pe = start+peOff internally; '
        'the two inv_init side conditions (pos0 <= start, pos0 even) are discharged by omega '
        'inside blockOK_cov. Single block %d, raw-hex mask. No parent.' % b0),
    'preamble': 'import Definitions.Def_GoldbachSieve\nimport Mathlib.Algebra.Ring.Parity',
    'source': 'Smoke test for emitter layout compression (no parent attachment).',
    'tags': ['smoke-test'],
}

# 前两次跑用 smoke_b0_absorb 时节点在搜索索引里查不到——真相是 publish job
# FAILED（formal statement 不编译），节点从未建成。现已修正 statement 形态
# （namespace + 短名 + GoldbachSieve preamble）。tid 用 publish-jobs/<jid>
# 权威路径回收（grp10/grp18 bootstrap 同款流程，不受搜索索引影响）。
NAME = 'Richstein2001.smoke_b0_v4'
prob['theorem_name'] = NAME
try:
    r = post('/submit-problem', {'problems': [prob]})
except Exception as e:
    print('submit-problem FAILED %r' % e)
    sys.exit(1)
errs = r.get('errors') or []
jobs = r.get('jobs') or []
if not jobs:
    print('submit-problem no jobs:', str(errs[0])[:200] if errs else str(r)[:300])
    sys.exit(1)
jid = jobs[0].get('job_id')
print('problem queued:', NAME, '| job:', jid)
tid = None
st = None
for _ in range(90):               # publish 一般 < 1 分钟
    d = g('/publish-jobs/' + str(jid))
    st = d.get('status')
    if st == 'PUBLISHED':
        tid = d.get('theorem_id')
        break
    if st in ('FAILED', 'ERROR'):
        print('publish FAILED:', str(d.get('error_message'))[:400])
        sys.exit(1)
    time.sleep(4)
if not tid:
    print('publish job not done after polling (last status=%r)' % st)
    sys.exit(2)
print('tid:', tid)

solpath = os.path.join(WD, 'p2m_sol_smoke_b0.lean')
open(solpath, 'w', encoding='utf-8').write(sol)
sid, st = submit_solution(tid, solpath, 'smoke test: blockOK by block index + internal omega')
print('submission:', sid, st)
if not sid:
    sys.exit(3)
for i in range(40):
    time.sleep(15)
    v = g('/verify?submission_id=' + sid)
    s = (v.get('status') or '').upper()
    print('  poll %d: %s' % (i + 1, s), flush=True)
    if s in ('ACCEPTED', 'CE', 'REJECTED', 'SORRY', 'TIMEOUT'):
        print('final:', s)
        if s != 'ACCEPTED':
            msg = v.get('message') or v.get('error') or ''
            print('detail:', str(msg)[:600])
        sys.exit(0 if s == 'ACCEPTED' else 4)
print('timeout waiting adjudication')
