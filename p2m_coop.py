#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多人协作幂等原语：所有会话共享一套「先查后建」逻辑。

原则：
  1. 建节点前，先查平台是否已有同名节点（搜索 + 父节点 decomposition 双路），有则采用。
  2. 交 sketch 前，先查父节点是否已有任何 PENDING/ACCEPTED 的 sketch，有则跳过。
  3. 生成 sketch 时，把别人创建/已证的 chunk 一并挂入（import 不区分作者）。
  4. 派 CI 前，过滤掉任何人已 Proved 的 chunk（pipeline stage 0 也会兜底跳过）。
"""
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from p2m_ci_api import g  # noqa: E402

NS = 'Richstein2001'
SKETCH_LIVE = ('PENDING', 'ACCEPTED', 'SKETCH_ACCEPTED')


def decomp_children(tid):
    """父节点全部有效 decomposition 的定理子节点 -> {短名: theorem_id}。

    这是别人会话已建 chunk 的最可靠来源（不依赖搜索索引刷新）。
    """
    out = {}
    d = g('/theorems/%s/decompositions' % tid)
    for dec in d.get('decompositions', []):
        if dec.get('deprecated_at'):
            continue
        for c in dec.get('children', []):
            nm = c.get('theorem_name') or ''
            if nm and c.get('theorem_id'):
                out[nm.split('.', 1)[-1]] = c['theorem_id']
    return out


def find_node(short_name):
    """按全名精确查找节点；搜索接口限 8 个下划线词，用尾段查询 + 全名校验。"""
    full = NS + '.' + short_name
    parts = short_name.split('_')
    seen = set()
    for q in ('_'.join(parts[-7:]), '_'.join(parts[-6:]), '_'.join(parts[:7])):
        if q in seen:
            continue
        seen.add(q)
        try:
            r = g('/theorems?limit=100&q=' + urllib.parse.quote(q))
        except Exception:
            continue
        for t in r.get('theorems', []):
            if t.get('theorem_name') == full and t.get('theorem_id'):
                return t['theorem_id']
    return None


def sketch_exists(tid):
    """父节点是否已有任何在途/已接受的 sketch 提交（任何人提交的都算）。"""
    try:
        subs = g('/theorems/%s/submissions' % tid).get('submissions', [])
    except Exception:
        return False
    return any(s.get('status') in SKETCH_LIVE for s in subs)


def node_statuses(tids):
    """并发查询 {key: theorem_id} 的状态 -> {key: status}。"""
    def one(kv):
        try:
            return kv[0], g('/theorems/' + kv[1]).get('status')
        except Exception:
            return kv[0], 'ERR'
    with ThreadPoolExecutor(max_workers=6) as ex:
        return dict(ex.map(one, tids.items()))


def filter_unproved(tids, cache=None, ttl=3600):
    """从 {key: tid} 里滤掉已 Proved 的（任何会话证的都算）。

    cache: 可选 {key: [ts, is_proved]}，Proved 永久缓存，其余 ttl 秒后重查。
    返回 (未证 {key: tid}, 已证 key 列表)。
    """
    now = time.time()
    fresh, stale = {}, []
    for k, tid in tids.items():
        v = (cache or {}).get(k)
        if v and v[1] and v[0] > now - ttl:
            continue                      # 永久缓存：已证
        if v and not v[1] and v[0] > now - ttl:
            fresh[k] = tid                # 未证缓存仍新鲜
        else:
            stale.append((k, tid))
    st = node_statuses(dict(stale))
    proved = []
    for k, s in st.items():
        if s == 'Proved':
            proved.append(k)
            if cache is not None:
                cache[k] = [now, True]
        elif k in dict(stale):
            if cache is not None:
                cache[k] = [now, False]
    open_ids = dict(fresh)
    open_ids.update({k: t for k, t in stale if k not in proved})
    return open_ids, proved
