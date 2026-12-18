#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把我们的 chunk 证书载荷导出成 goldbach.tech 的 LUCAS 见证格式。

背景（实测结论）：
  * goldbach.tech 的有限区间见证表 research/checkpoint/verify_rfc1_batch2.py 里
    LUCAS[n] = (见证底数, n-1 的全部不同素因子)，再递归验素；
  * 我们的 chunk 证书里每个见证 q 带一条 Pocklington 记录
    {a, F, R, ps=[(f,e)…], fr}，满足 q-1 = F * R，F = (∏ f_i^{e_i}) * fr，
    fr 是素数（我们的池 + 嵌套 Pocklington 保证），F 是已完全分解的部分。

两边是同一族数据：底数 + q-1 的分解。差别只在组织方式（他们按单个 n 列表，
我们按块打包）和分解深度（他们要 q-1 的完整分解，我们只要 F > √q 的部分）。

本脚本把我们的载荷翻译成他们的 schema：
  LUCAS[q] = (base, distinct_prime_divisors_of_q_minus_1)
其中 q-1 的完整分解 = 我们已知的 F 的分解 ∪ 余因子 R 的分解（R < 2^23，试除即可）。

用法：
  python p2m_export_lucas.py 52677360            # 导出单个块
  python p2m_export_lucas.py --all               # 导出所有已有 walk23 的块
"""
import argparse
import json
import os
import sys

WD = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(WD, 'exports')

MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def is_prime(n):
    """确定性 Miller-Rabin（底数集对 n < 3.3e24 有效）。"""
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in MR_BASES:
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def factorize(n, limit=2 ** 24):
    """试除分解 n（n < 2^24 时够快）。返回 {素数: 指数}，失败返回 None。"""
    if n <= 1:
        return {}
    out = {}
    d = 2
    while d * d <= n and d <= limit:
        if n % d == 0:
            e = 0
            while n % d == 0:
                n //= d
                e += 1
            out[d] = e
        d += 1 if d == 2 else 2
    if n > 1:
        if n > limit:
            return None
        out[n] = out.get(n, 0) + 1
    return out


def export_block(B):
    src = os.path.join(WD, 'p2m_block_%d_walk23.json' % B)
    if not os.path.isfile(src):
        return None
    d = json.load(open(src, encoding='utf-8'))
    certs = d.get('certs') or {}
    lucas = {}
    stats = {'certs': 0, 'fr_prime': 0, 'r_factored': 0, 'r_failed': 0}
    for q, rec in certs.items():
        q = int(q)
        R = int(rec['R'])
        F = int(rec['F'])
        fr = int(rec.get('fr', 1))
        a = int(rec['a'])
        ps = [(int(f), int(e)) for f, e in (rec.get('ps') or [])]
        fac = {}
        for f, e in ps:
            fac[f] = fac.get(f, 0) + e
        if fr > 1:
            if is_prime(fr):
                fac[fr] = fac.get(fr, 0) + 1
                stats['fr_prime'] += 1
            else:
                sub = factorize(fr)
                if sub is None:
                    stats['r_failed'] += 1
                else:
                    for f, e in sub.items():
                        fac[f] = fac.get(f, 0) + e
        rf = factorize(R) if R > 1 else {}
        if rf is None:
            stats['r_failed'] += 1
            rf = {}
        else:
            stats['r_factored'] += 1
        for f, e in rf.items():
            fac[f] = fac.get(f, 0) + e
        # q-1 的完整分解 = F 的分解 + R 的分解
        prod = 1
        for f, e in fac.items():
            prod *= f ** e
        if prod != q - 1:
            # 分解不完整（例如 R 太大），退回到只给已知的部分
            fac.setdefault('__partial__', 1)
        lucas[str(q)] = {
            'base': a,
            'factors': [[f, e] for f, e in sorted(fac.items())],
            'factored_part_F': F,
            'cofactor_R': R,
            'pocklington_F_gt_sqrt_q': F * F > q,
        }
        stats['certs'] += 1
    out = {
        'schema': 'goldbach-tech-lucas-witness/1',
        'block': B,
        'range': [d.get('start'), d.get('end')],
        'source': 'p2m_block_%d_walk23.json' % B,
        'note': 'q-1 的完整素因子分解 + 见证底数，与 goldbach.tech LUCAS[n]=(base, distinct primes of n-1) 同形；'
                'factors 里的 F 为已完全分解部分（R 为未分解余因子），满足 Pocklington 条件 F > sqrt(q)',
        'stats': stats,
        'lucas': lucas,
    }
    os.makedirs(OUTDIR, exist_ok=True)
    p = os.path.join(OUTDIR, 'lucas_%d.json' % B)
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return p, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('block', nargs='*', type=int)
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    blocks = list(a.block)
    if a.all:
        for f in os.listdir(WD):
            if f.startswith('p2m_block_') and f.endswith('_walk23.json'):
                blocks.append(int(f[len('p2m_block_'):-len('_walk23.json')]))
    blocks = sorted(set(blocks))
    if not blocks:
        print('nothing to export')
        return 0
    tot = {'certs': 0, 'fr_prime': 0, 'r_factored': 0, 'r_failed': 0}
    for B in blocks:
        r = export_block(B)
        if not r:
            print('skip %d (no walk23)' % B)
            continue
        p, st = r
        for k in tot:
            tot[k] += st.get(k, 0)
        print('%d -> %s  certs=%d fr_prime=%d r_factored=%d r_failed=%d'
              % (B, os.path.basename(p), st['certs'], st['fr_prime'], st['r_factored'], st['r_failed']))
    print('TOTAL', json.dumps(tot))
    return 0


if __name__ == '__main__':
    sys.exit(main())
