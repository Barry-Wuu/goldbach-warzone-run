#!/usr/bin/env python3
"""盯守 grp25 part_5 收官进度：214 未证 chunk -> 81 link -> 父节点。
每 3 分钟一轮；全收官写标记并退出。抗休眠：重跑即从当前状态接续。
"""
import os, sys, json, time
from datetime import datetime
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p2m_ci_api import g

HERE = os.path.dirname(os.path.abspath(__file__))
OPEN_PLAN = os.path.join(HERE, 'chunk_plan_grp25_p5_open.json')
LINKS = os.path.join(HERE, 'grp25_p5_links.json')
LOG = '/tmp/grp25_p5_watch.log'
FLAG = '/tmp/grp25_p5_done.flag'
PARENT_TID = None  # 从 links 推不出，收官时手工查
INTERVAL = 180

def log(line):
    s = '%s %s' % (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), line)
    print(s, flush=True)
    with open(LOG, 'a') as f:
        f.write(s + '\n')

def status_of(tid):
    try:
        return g('/theorems/' + tid).get('status')
    except Exception:
        return 'ERR'

plan = json.load(open(OPEN_PLAN))
links = json.load(open(LINKS))
chunk_keys = [k for k in plan if isinstance(plan[k], dict) and plan[k].get('tid')]
link_items = [(lab, rec['tid']) for lab, rec in links.items() if rec.get('tid')]

def batch(tids):
    with ThreadPoolExecutor(20) as ex:
        return list(ex.map(status_of, tids))

round_no = 0
while True:
    round_no += 1
    cs = batch([plan[k]['tid'] for k in chunk_keys])
    cc = Counter(cs)
    ls = batch([tid for _, tid in link_items])
    lc = Counter(ls)
    open_chunks = sum(1 for s in cs if s != 'Proved')
    open_links = [(lab, s) for (lab, _), s in zip(link_items, ls) if s != 'Proved']
    log('round%d chunk %d/%d Proved (open=%d) | link %d/%d Proved | open links=%s' % (
        round_no, cc.get('Proved', 0), len(chunk_keys), open_chunks,
        lc.get('Proved', 0), len(link_items), [x[0] for x in open_links]))
    if open_chunks == 0 and not open_links:
        log('ALL_DONE -> 214 chunk + 81 link 全 Proved，可提交父节点归约')
        with open(FLAG, 'w') as f:
            f.write(datetime.now().isoformat())
        break
    time.sleep(INTERVAL)
