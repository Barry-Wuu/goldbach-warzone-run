# -*- coding: utf-8 -*-
"""独立回放校验：解析 emit 出来的 solution，逐条重算 stepOK/certOK/seg/finOK。

不依赖平台，直接在本地把 solution 的每个十六进制块解码成
(d, a, k, R, [(f,e)...]) 记录，重放覆盖走法，并复算 Lean 侧的
certOK 全部条件（fOK / Pocklington 阶条件 / q<(F+1)^2）。

用法: python verify_sol.py <solution.lean>
"""
import os, re, sys
sys.path.insert(0, '/workspace/warzone')
from p2m_gen import SPM3, EV
from p2m_fastfactor import isprime

# Lean 侧 fOK 的精确参数（main() 从 solution 源码里自动探测）：
#   F_LIMIT   : fOK 的上界（ext2=1350048048, ext3=1773504768）
#   POOL_MAX  : 素数池 PR 覆盖到的素数上界（ext2=36742, ext3=42112）
#   PR_TIER   : fpool 里切到素数池 PR 的下界（ext2=36864, ext3=42436）
# 阶乘层固定为 2!/8!/80!/177!，界分别是 9/81/6561/31684。
F_LIMIT = 1350048048
POOL_MAX = 36742
PR_TIER = 36864
DMASK, FMASK, EMASK, RMASK = 8191, 32767, 15, 8388607
FACT_TIERS = (9, 81, 6561, 31684)      # 对应池 2!/8!/80!/177!


def emask(d, lo):
    return ((EV % (1 << d)) >> lo) << lo


def decode_chunk(G):
    out = []
    while G > 1:
        d = G & DMASK
        a = 2 + ((G >> 13) & 1)
        k = (G >> 14) & 3
        R = (G >> 16) & RMASK
        pay = G >> 39
        ps = []
        for _ in range(k):
            f = pay & FMASK
            e = (pay >> 15) & EMASK
            ps.append((f, e))
            pay >>= 19
        out.append((d, a, R, ps))
        G >>= 39 + 19 * k
    return out


def fok(f):
    """精确复刻 Lean 的 fOK：f 是素数，且与所在层的池互素。

    阶乘层里素数 f 必然大于该层的阶乘参数 -> 互素；
    素数池层里要求 f > POOL_MAX（否则 f 自己就在池里，gcd != 1）。
    """
    if f == 2:
        return True
    if f < 2 or f > F_LIMIT:
        return False
    if not isprime(f):
        return False
    for tier in FACT_TIERS:
        if f < tier:
            return True
    if f < PR_TIER:
        return True
    return f > POOL_MAX


def check_cert(q, a, R, ps):
    if not (1 <= R < 1 << 24):
        return 'R range'
    if q >= 1 << 48:
        return 'q 2^48'
    F = (q - 1) // R
    if R * F + 1 != q:
        return 'R*(q-1)/R+1 != q'
    P = 1
    for (f, e) in ps:
        if not fok(f):
            return 'pair f not fOK: %d' % f
        if e < 1 or e > 15:
            return 'pair e'
        P *= f ** e
    if F % P or F // P * P != F:
        return 'prodP not divisor'
    fr = F // P
    if not fok(fr):
        return 'fr not fOK: %d' % fr
    if not q < (F + 1) ** 2:
        return 'q >= (F+1)^2'
    y = pow(a, R, q)
    if pow(y, F, q) != 1:
        return 'a^F != 1'
    if pow(y, F // fr, q) == 1:
        return 'order fr too small'
    for (f, e) in ps:
        if pow(y, F // f, q) == 1:
            return 'order f too small'
    return None


def main():
    path = sys.argv[1]
    src = open(path, encoding='utf-8').read()
    global F_LIMIT
    global F_LIMIT, POOL_MAX, PR_TIER
    # 环境变量优先：定义导入（框架不内联）的 solution 里没有 fOK 字面量，
    # 探测不到，调用方必须按模板显式传参（见 p2m_tpl_params.py）。
    if os.environ.get('P2M_FOK_LIMIT'):
        F_LIMIT = int(os.environ['P2M_FOK_LIMIT'])
    if os.environ.get('P2M_POOL_MAX'):
        POOL_MAX = int(os.environ['P2M_POOL_MAX'])
    if os.environ.get('P2M_PR_TIER'):
        PR_TIER = int(os.environ['P2M_PR_TIER'])
    m = re.search(r'Nat\.ble f (\d+)', src)
    if m and not os.environ.get('P2M_FOK_LIMIT'):
        F_LIMIT = int(m.group(1))
    m = re.search(r'allg PR 1 (\d+) 20', src)
    if m and not os.environ.get('P2M_POOL_MAX'):
        POOL_MAX = int(m.group(1)) + 1
    m = re.search(r'cond \(Nat\.blt f (\d+)\) \(Nat\.factorial \d+\) PR', src)
    if m and not os.environ.get('P2M_PR_TIER'):
        PR_TIER = int(m.group(1))
    print('fOK: limit=%d pool_max=%d pr_tier=%d' % (F_LIMIT, POOL_MAX, PR_TIER))
    # 命题结构自检：Lean 命题里的 /\ 后面必须换行，
    # 否则会被 Python 续行吃掉，拼成一行 -> HDiv Prop 之类的 CE。
    for pat in ('Nat.Prime) p /', '20000000) q /'):
        if pat + chr(92) + chr(10) not in src:
            print('  !! 命题结构损坏：%s 后面没有反斜杠+换行' % pat)
            sys.exit(2)
    if PR_TIER <= POOL_MAX:
        print('  !! 素数池盲区：PR 层起点 %d <= 池上界 %d，'
              '落在两者之间的素数 fr 会被 fOK 判 false' % (PR_TIER, POOL_MAX))
        sys.exit(2)
    blocks = {}
    for m in re.finditer(r'def D(\d+) : List Nat := \[(.*?)\]', src, re.S):
        i = int(m.group(1))
        blocks[i] = [int(x, 16) for x in m.group(2).split(',') if x.strip()]
    segs = {}
    for m in re.finditer(r'theorem S(\d+) : RSFrame\.seg (\d+) (\d+) (0x[0-9a-f]+) (\d+) 0x0 D(\d+) (\d+) = true', src):
        i = int(m.group(1))
        segs[i] = (int(m.group(2)), int(m.group(3)), int(m.group(4), 16), int(m.group(5)))
    fins = {}
    for m in re.finditer(r'theorem F(\d+) : RSFrame\.finOK (\d+) (\d+) (\d+) (0x[0-9a-f]+) = true', src):
        i = int(m.group(1))
        fins[i] = (int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5), 16))
    # 2026-12-21 布局：blockOK 只传块号 b + peOff（内部派生 start=b*1e6、
    # pos0=start-8192、fin=start+1e6、pe=start+peOff），Me 字段同上两种形式。
    # 与旧格式（blockOK 后跟 start fin pe Me pos0 fuel D）按 ME 的 0x 前缀
    # 位置天然互斥，不会误匹配。
    for m in re.finditer(
            r'theorem B(\d+) : blockOK (\d+) (\d+) '
            r'(?:0x([0-9a-f]+)|\(0x([0-9a-f]+) \* 16 \^ (\d+) \+ run5 (\d+)\))'
            r' (\d+) D(\d+) = true', src):
        i = int(m.group(1))
        b0 = int(m.group(2))
        peOff = int(m.group(3))
        start = b0 * 1000000
        pe = start + peOff
        fin = start + 1000000
        pos0 = start - 8190
        if m.group(4) is not None:      # 裸 hex
            me = int(m.group(4), 16)
        else:                           # run5 表达式
            prefix = m.group(5); k = int(m.group(6))
            run5 = 0
            for _ in range(k):
                run5 = run5 * 16 + 5
            me = int(prefix, 16) * (16 ** k) + run5
        segs[i] = (start, pe, me, pos0)
        fins[i] = (start, fin, pe, me)
    # 新版布局：S/F 合并成 blockOK 单定理（start fin pe Me pos0 D_i fuel），
    # 一行同时提供 seg 与 finOK 的回放参数。
    # Me 字段两种形式：裸 hex（0x...) 或 run5 游程压缩
    #   (0x<prefix> * 16 ^ k + run5 k)   —— 后者需求值 Me = prefix*16^k + run5(k)。
    # 正则 group：g1=i g2=start g3=fin g4=pe
    #   g5=裸hex | (g6=prefix g7=16^k指数 g8=run5参数)   g9=pos0 g10=fuel g11=D_index
    for m in re.finditer(
            r'theorem B(\d+) : blockOK (\d+) (\d+) (\d+) '
            r'(?:0x([0-9a-f]+)|\(0x([0-9a-f]+) \* 16 \^ (\d+) \+ run5 (\d+)\))'
            r' (\d+) (\d+) D(\d+) = true', src):
        i = int(m.group(1))
        start = int(m.group(2)); fin = int(m.group(3)); pe = int(m.group(4))
        if m.group(5) is not None:      # 裸 hex
            me = int(m.group(5), 16)
        else:                           # run5 表达式
            prefix = m.group(6); k = int(m.group(7))
            run5 = 0
            for _ in range(k):
                run5 = run5 * 16 + 5
            me = int(prefix, 16) * (16 ** k) + run5
        pos0 = int(m.group(9))
        segs[i] = (start, pe, me, pos0)
        fins[i] = (start, fin, pe, me)
    print('解析到 %d 段 seg / %d 段 finOK' % (len(segs), len(fins)))
    bad = 0
    for i in sorted(segs):
        start, pe, Me, pos0 = segs[i]
        pos, M = pos0, 0
        recs = []
        for G in blocks.get(i, []):
            recs.extend(decode_chunk(G))
        for (d, a, R, ps) in recs:
            if not (3 <= pos + d) or d > 32768:
                print('  段%d: d 越界 d=%d pos=%d' % (i, d, pos)); bad += 1; break
            # Lean 的 Nat.sub 是截断减法：pos<=start 时 lo=start-pos，否则 lo=0
            if pos <= start:
                lo = start - pos
            else:
                lo = 0
            e = emask(d, lo)
            if (M & e) != e:
                print('  段%d: 掩码未覆盖 d=%d pos=%d' % (i, d, pos)); bad += 1; break
            q = pos + d - 3
            if q % 2 != 1:
                print('  段%d: q 偶数' % i); bad += 1; break
            why = check_cert(q, a, R, ps)
            if why:
                print('  段%d: 证书失败 %s (q=%d R=%d)' % (i, why, q, R)); bad += 1; break
            pos += d
            M = (M >> d) | SPM3
        else:
            if pos != pe:
                print('  段%d: 终点不符 pos=%d pe=%d' % (i, pos, pe)); bad += 1
            elif M != Me:
                print('  段%d: 掩码不符' % i); bad += 1
            else:
                fs, fin, fpos, fM = fins[i]
                if not (fpos <= fin and fin - fpos <= 32768):
                    print('  段%d: finOK 越界' % i); bad += 1
                else:
                    fe = emask(fin - fpos, (start - fpos) if fpos <= start else 0)
                    if (fM & fe) != fe:
                        print('  段%d: finOK 掩码未覆盖' % i); bad += 1
                    else:
                        print('  段%d OK  记录=%d  pos %d->%d' % (i, len(recs), pos0, pos))
    print('总计 %d 段，异常 %d' % (len(segs), bad))
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
