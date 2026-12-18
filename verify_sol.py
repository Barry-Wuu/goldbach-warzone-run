# -*- coding: utf-8 -*-
"""独立回放校验：解析 emit 出来的 solution，逐条重算 stepOK/certOK/seg/finOK。

不依赖平台，直接在本地把 solution 的每个十六进制块解码成
(d, a, k, R, [(f,e)...]) 记录，重放覆盖走法，并复算 Lean 侧的
certOK 全部条件（fOK / Pocklington 阶条件 / q<(F+1)^2）。

用法: python verify_sol.py <solution.lean>
"""
import re, sys
sys.path.insert(0, '/workspace/warzone')
from p2m_gen import SPM3, EV
from p2m_fastfactor import isprime

F_LIMIT = 1350048048      # fOK 上限；main() 会从 solution 源码里自动探测
                         # ext2=1350048048, ext3=1773504768
DMASK, FMASK, EMASK, RMASK = 8191, 32767, 15, 8388607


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
        if not (2 <= f <= F_LIMIT) or not isprime(f):
            return 'pair f not fOK: %d' % f
        if e < 1 or e > 15:
            return 'pair e'
        P *= f ** e
    if F % P or F // P * P != F:
        return 'prodP not divisor'
    fr = F // P
    if fr > F_LIMIT:
        return 'fr over fOK limit'
    if not (fr == 2 or isprime(fr)):
        return 'fr not prime'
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
    m = re.search(r'Nat\.ble f (\d+)', src)
    if m:
        F_LIMIT = int(m.group(1))
    print('fOK 上限 %d' % F_LIMIT)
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
