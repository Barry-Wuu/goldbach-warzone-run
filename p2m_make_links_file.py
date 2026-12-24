#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成某 grp/part 的 links 兜底文件（父归约用）。

平台只有在**提交证明**时才建分解树，所以父节点第一次归约需要一份「全部 link」的
清单文件。格式：{"s51": {"name":..., "tid":..., "status":...}, ...}
"""
import argparse, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_zone_seg as ZSEG
from p2m_ci_api import g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grp', required=True)
    ap.add_argument('--part', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    # 标签可能带字母后缀（幽灵预留名的 '<s>b' 变体），纯数字正则会漏
    pat = re.compile(re.escape(ZSEG.seg_for_part(a.part)) + '_' + a.part + '_' + a.grp + r'_s(\d+)([a-z]?)$')

    def page(off):
        return g('/theorems?q=%s&limit=200&offset=%d&view=compact' % (a.grp, off))

    total = g('/theorems?q=%s&limit=200&offset=0&view=compact' % a.grp).get('total') or 0
    out = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for res in ex.map(page, range(0, total, 200)):
            for t in (res.get('theorems') or []):
                m = pat.search(t.get('theorem_name') or '')
                if m:
                    lab = 's%s%s' % (m.group(1), m.group(2) or '')
                    out[lab] = {
                        'name': t.get('theorem_name'), 'tid': t.get('theorem_id'),
                        'status': t.get('status')}
    p = os.path.join(WD, a.out)
    json.dump(out, open(p, 'w', encoding='utf-8'), indent=1)
    prov = sum(1 for v in out.values() if v['status'] == 'Proved')
    print('%s: %d 个 link，已证 %d -> %s' % (a.grp, len(out), prov, p))


if __name__ == '__main__':
    main()
