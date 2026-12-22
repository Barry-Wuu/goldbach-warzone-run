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
import json, os, sys, threading, time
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


def one(s):
    label = 's%02d' % s
    nm = prep.link_name(s)
    # 1) 平台上已存在（前序 run 提交过但没落盘）
    t = prep.find_tid(nm)
    if t:
        return label, t, 'found'
    # 2) 提交 plain 名
    r = submit_one(prep.link_prob(s, ''), 'link ' + label)
    if r == 'ALREADY':
        t = resolve_already(nm)
        if t:
            return label, t, 'found-after-already'
        # 预留名坑：plain 名被占但节点查不到 → 回退 b 变体
        lab2 = label + 'b'
        r2 = submit_one(prep.link_prob(s, 'b'), 'link ' + lab2)
        if r2 == 'ALREADY':
            r2 = resolve_already(prep.link_name(s, 'b'))
        if r2 and r2 != 'ALREADY':
            return lab2, r2, 'created-b'
        return label, None, 'failed'
    if r:
        return label, r, 'created'
    return label, None, 'failed'


def main():
    links = load_json(prep.LINKS)
    log('registry=%s 已有 link=%d；并发建 %d link（workers=%d，%d 块/link）'
        % (os.path.basename(prep.LINKS), len(links), prep.NLINK, MAX_WORKERS, prep.LINK_BLOCKS))

    saved = {k: v for k, v in links.items() if v}
    todo = [s for s in range(1, prep.NLINK + 1)
            if not (saved.get('s%02d' % s) or saved.get('s%02db' % s))]
    log('待建：%d 个 %s' % (len(todo), todo))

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
