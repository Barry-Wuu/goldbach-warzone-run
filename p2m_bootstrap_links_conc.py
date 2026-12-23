#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发建 20 link（唯一允许的 link 新建入口；旧版串行 links 阶段已从 prep 移除）。

背景：p2m_grp05_prep.py 旧 links 阶段是串行 for 循环（每个 link 等 publish job），
20 个 link 要跑很久（实测 15s/link → 5 分钟+），且默认 80 link 结构已淘汰。
本脚本复用 prep 的 link_prob/名字/statement/source（保证与平台挂树格式完全一致），
改用 ThreadPoolExecutor 并发提交，每建好一个就落盘 registry（防取消丢失）。

幂等与续跑：
  - registry 里已有 tid 的 link 直接跳过；
  - 先 find_tid 按名字查平台（前序被取消的 run 可能已提交但没落盘）；
  - submit 报 already exists 时轮询 find_tid（搜索索引滞后，24×8s）；
  - 仅当 plain 名报 already 且 find_tid 一直查不到（预留名坑）才回退 b 变体，
    避免瞬时失败误建重复区间。

用法（默认 part_8 grp01；参数走环境变量，便于依次打 grp02..grp25）：
  P2M_API_KEY=xxx P2M_GRP=grp01 P2M_PART=part_8 P2M_GRPBASE=57000000 \
  P2M_PARENT_TID=bff19d8a-0cf0-5652-a883-7ce5d97812a0 \
  P2M_NLINK=20 P2M_LINK_BLOCKS=2000 P2M_NCHUNK=100 P2M_CHUNK=20 P2M_TAG=p8 \
  python p2m_bootstrap_links_conc.py
"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

WD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, WD)
import p2m_grp05_prep as prep

LOCK = threading.Lock()
MAX_WORKERS = int(os.environ.get('P2M_BOOT_WORKERS', '12'))


def log(*args):
    with LOCK:
        print('[bootstrap-links %s]' % time.strftime('%H:%M:%S'), *args, flush=True)


def load_json(path):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}


def save_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def submit_one(prob, tag):
    """提交单个问题并等 publish job。返回 tid | 'ALREADY' | None。"""
    try:
        r = prep.post('/submit-problem', {'problems': [prob]})
    except Exception as e:
        log('%s submit FAILED %r' % (tag, repr(e)[:120]))
        return None
    errs = r.get('errors') or []
    if errs and any('already exists' in str(e) for e in errs):
        return 'ALREADY'
    jobs = r.get('jobs') or []
    if not jobs:
        # 新 API 可能直接回 theorem_id；否则当失败
        return r.get('theorem_id')
    jid = jobs[0].get('job_id')
    for _ in range(40):
        time.sleep(4)
        try:
            d = prep.g('/publish-jobs/%s' % jid)
        except Exception:
            continue
        st = d.get('status')
        if st == 'PUBLISHED':
            return d.get('theorem_id')
        if st in ('FAILED', 'ERROR'):
            log('%s publish FAILED: %s' % (tag, str(d.get('error_message', ''))[:120]))
            return None
    return None


def resolve_already(nm):
    """already exists 后按名字轮询找 tid（搜索索引滞后，最多 24×8s）。"""
    for _ in range(24):
        time.sleep(8)
        t = prep.find_tid(nm)
        if t:
            return t
    return None


def link_range_ok(tid, lo, hi):
    """同名节点是不是我们这次要的区间？

    2026-12-23 grp05 事故：平台上已有一条 80-link（500 块/link）流水线建了
    s01..s80，我们这边是 20-link（2000 块/link）结构。旧逻辑只要 find_tid 找到
    同名节点就照单全收，于是把 500 块的 link 当成 2000 块用 —— plan 里多出
    2200 条、link 区间断裂、父归约永远合不拢（link 数=0、todo=0，40 核空转）。
    现在必须校验区间，区间不符就当「名字被占」，换后缀名重建。
    """
    try:
        d = prep.g('/theorems/%s' % tid)
    except Exception:
        return False
    fs = d.get('formal_statement') or ''
    m = re.search(r'hlo\s*:\s*(\d+)\s*<=\s*b.*?hhi\s*:\s*b\s*<\s*(\d+)', fs, re.S)
    if not m:
        return False
    return int(m.group(1)) == int(lo) and int(m.group(2)) == int(hi)


def one(s):
    label = 's%02d' % s
    lo = prep.link_b0(s)
    hi = lo + prep.LINK_BLOCKS
    # 名字后缀阶梯：plain -> b -> c -> d ...（平台名被占时逐个试）
    for suf in ('', 'b', 'c', 'd', 'e'):
        nm = prep.link_name(s, suf)
        t = prep.find_tid(nm)
        if t:
            if link_range_ok(t, lo, hi):
                return (label + suf), t, ('found' if not suf else 'found-' + suf)
            log('%s: 同名节点区间不符（期望 [%d,%d)），换后缀' % (nm, lo, hi))
            continue
        r = submit_one(prep.link_prob(s, suf), 'link ' + nm)
        if r == 'ALREADY':
            t = resolve_already(nm)
            if t:
                if link_range_ok(t, lo, hi):
                    return (label + suf), t, ('found-after-already' if not suf else 'found-after-already-' + suf)
                log('%s: already 的节点区间也不符，换后缀' % nm)
                continue
            # 预留名坑：plain 名被占但节点查不到 -> 试下一个后缀
            log('%s: 名字被占且查不到节点，试下一个后缀' % nm)
            continue
        if r:
            return (label + suf), r, ('created' if not suf else 'created-' + suf)
        log('%s: 提交失败' % nm)
    return label, None, 'failed'


def main():
    links = load_json(prep.LINKS)
    log('registry=%s 已有 link=%d；并发建 %d link（workers=%d，%d 块/link）'
        % (os.path.basename(prep.LINKS), len(links), prep.NLINK, MAX_WORKERS, prep.LINK_BLOCKS))

    # 2026-12-23 grp05 教训：登记里可能残留**别的切分**建的同名 link（如 2000 块的
    # s06b，而现在是 500 块/link 的 80-link 结构）。旧逻辑「登记里有 s06b 就当 s06 建好了」，
    # 会让 plain s06 永远不补，父归约的区间链就断在这里。
    # 改成：每个 link 都重新按**区间**核对（one() 内部 find_tid + link_range_ok），
    # 对不上就另建后缀名，登记整个重建。
    saved = {}
    todo = list(range(1, prep.NLINK + 1))
    log('待建/待核对：%d 个 link（逐个按区间核对）' % len(todo))

    fails = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(one, s): s for s in todo}
        for f in as_completed(futs):
            label, tid, how = f.result()
            if tid:
                with LOCK:
                    saved[label] = tid
                    save_json(prep.LINKS, saved)
            else:
                fails.append(label)
            log('%s: %s %s' % (label, how, tid or ''))

    # open_links（新节点全是 Open）+ parent_tids
    openl = {}
    for lab, tid in sorted(saved.items()):
        try:
            st = prep.g('/theorems/%s' % tid).get('status')
        except Exception:
            st = None
        if st != 'Proved':
            openl[lab] = tid
    save_json(prep.OPEN_LINKS, openl)
    save_json(prep.PARENTS, {prep.GRP: prep.PARENT_TID})
    log('DONE links=%d/%d open=%d failed=%s' % (len(saved), prep.NLINK, len(openl), fails))
    if fails or len(saved) < prep.NLINK:
        sys.exit(1)


if __name__ == '__main__':
    main()
