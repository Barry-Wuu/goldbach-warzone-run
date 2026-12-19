#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把出洞的 20 块 chunk 节点拆成两个 10 块子节点（通用版，支持任意战区）。

为什么要拆
----------
证书的「余因子」fr = F / prodP(ps) 必须 <= fOK 上限，而 fOK 上限 = (POOL_MAX+1)^2 - 1，
POOL_MAX 又被「池字面量体积」卡住：ext4 的 PR 字面量比 ext2 大 12.7 KB，
20 块一个文件已经贴着 1 MB 上限（1,048,576 B），塞不下宽池。

拆成 10 块后文件体积减半（框架 53.8 KB + 10 块数据 ~500 KB ≈ 555 KB），
宽池（POOL 77383 / fOK 5,988,285,455）装得下，洞随之消失；
而且以后池子还能再往宽走（PR 字面量还有 ~490 KB 余量）。

产物
----
  split_chunks_<zone>.json  = { "<chunk 号>": {"b0":..., "halves":[{name,tid,b0,nb},...]}, ... }
link 的归约证明据此把原来的 1 个 chunk 分支换成 2 个半块分支
（见 p2m_sweep.py 的 expand_split）。

用法:
  python p2m_zone_split.py --zone grp05 --prep p2m_grp05_prep --chunks 473,683 [--create]
"""
import argparse, importlib.util, json, os, sys, time

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
from p2m_ci_api import g, post

REG_TMPL = 'split_chunks_%s.json'
BATCH_PAUSE = float(os.environ.get('P2M_BATCH_PAUSE', '4'))


def log(*a):
    print('[split %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def load_prep(name):
    spec = importlib.util.spec_from_file_location('prep_' + name, os.path.join(WD, name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def find_tid(name):
    # 平台检索对长串分词会失效（只按最后两段查），再按全名精确比对
    suffix = '_'.join(name.split('_')[-2:])
    for off in (0, 100):
        try:
            r = g('/theorems?limit=100&view=compact&q=%s&offset=%d' % (suffix, off))
        except Exception:
            return None
        for t in (r.get('theorems') or []):
            if t.get('theorem_name') == name:
                return t.get('theorem_id')
        if len(r.get('theorems') or []) < 100:
            break
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--zone', required=True)
    ap.add_argument('--prep', required=True, help='战区备料模块名（提供 chunk_name/theorem_body 等）')
    ap.add_argument('--chunks', default='', help='逗号分隔的 chunk 号')
    ap.add_argument('--create', action='store_true')
    a = ap.parse_args()

    M = load_prep(a.prep)
    REG = os.path.join(WD, REG_TMPL % a.zone)
    HALF = 10

    def half_name(k, h):
        # 战区的 chunk 节点都是 b 变体（plain 名被平台预留），半块节点沿用 b 前缀
        return M.chunk_name(k) + 'b_h%d' % h

    def half_prob(k, h):
        nm = half_name(k, h)
        b0 = M.chunk_b0(k) + (h - 1) * HALF
        link = 's%02d' % ((k - 1) // M.NCHUNK + 1)
        return {
            'theorem_name': nm,
            'theorem_title': 'Segmented sieve witnesses, blocks %d-%d (%s chunk %d half %d of 2)'
                             % (b0, b0 + HALF - 1, a.zone, k, h),
            'formal_statement': M.theorem_body(M.short(nm), b0, b0 + HALF),
            'natural_language_statement': M.natural_language(
                b0, b0 + HALF,
                'one of the two contiguous 10-block halves of chunk %d of link %s' % (k, link),
                M.PREFIX + link),
            'preamble': M.PREAMBLE,
            'source': M.SOURCE,
            'tags': M.TAGS,
        }

    ks = [int(x) for x in a.chunks.split(',') if x.strip()]
    try:
        reg = json.load(open(REG, encoding='utf-8'))
    except Exception:
        reg = {}
    for k in ks:
        entry = reg.get(str(k)) or {'b0': M.chunk_b0(k), 'halves': []}
        entry['halves'] = entry.get('halves') or [{}, {}]
        for h in (1, 2):
            nm = half_name(k, h)
            b0 = entry['b0'] + (h - 1) * HALF
            entry['halves'][h - 1].update({'name': nm, 'b0': b0, 'nb': HALF})
            if entry['halves'][h - 1].get('tid'):
                continue
            tid = find_tid(nm)
            if tid:
                entry['halves'][h - 1]['tid'] = tid
                log('%s -> %s（已存在）' % (nm, tid))
                continue
            if not a.create:
                log('%s 不存在（--create 才建）' % nm)
                continue
            try:
                r = post('/submit-problem', {'problems': [half_prob(k, h)]})
                jobs = r.get('jobs') or []
                errs = r.get('errors') or []
                log('%s -> %s' % (nm, ('%d jobs' % len(jobs)) if jobs else ('错误: %s' % str(errs)[:160])))
            except Exception as e:
                log('%s -> 提交异常 %r' % (nm, e))
            time.sleep(BATCH_PAUSE)
        reg[str(k)] = entry
        json.dump(reg, open(REG, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    log('%s 拆块登记: %d 个 chunk' % (a.zone, len(reg)))
    for k, e in sorted(reg.items(), key=lambda kv: int(kv[0])):
        log('  k%s b0=%d halves=%s' % (k, e['b0'],
                                      [(x.get('name'), bool(x.get('tid'))) for x in e.get('halves', [])]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
