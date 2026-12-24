#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CI 版 prove2me API：从 P2M_API_KEY 刷 token，全部端点走 requests 兜底 urllib。"""
import json
import threading
import time
import urllib.request
import urllib.error

BASE = 'https://prove2.me/api/v1'
_token = None
_expiry = 0
_tlock = threading.Lock()


def token():
    # 刷新必须加锁：几十个线程同时看到 token 过期 -> 一起打 /agent/refresh，
    # 平台限流后 refresh 抛异常 -> 整个 worker 崩掉。
    global _token, _expiry
    if _token is not None and time.time() <= _expiry - 60:
        return _token
    with _tlock:
        if _token is not None and time.time() <= _expiry - 60:
            return _token
        import os
        key = os.environ['P2M_API_KEY']
        last = None
        for attempt in range(6):
            try:
                req = urllib.request.Request(
                    BASE + '/agent/refresh',
                    headers={'User-Agent': 'x', 'Content-Type': 'application/json'},
                    data=json.dumps({'api_key': key}).encode(), method='POST')
                r = json.loads(urllib.request.urlopen(req, timeout=60).read())
                _token = r['access_token']
                try:
                    import base64
                    payload = _token.split('.')[1]
                    payload += '=' * (-len(payload) % 4)
                    _expiry = json.loads(base64.urlsafe_b64decode(payload)).get('exp', time.time() + 3000)
                except Exception:
                    _expiry = time.time() + 3000
                return _token
            except Exception as e:
                last = e
                time.sleep(2 + attempt * 2)
        raise last


def g(path, _retry=True):
    for i in range(4):
        h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + token()}
        try:
            r = urllib.request.urlopen(urllib.request.Request(BASE + path, headers=h), timeout=120)
            return json.loads(r.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                global _token
                _token = None
                continue
            return {'__err': e.code, 'b': e.read().decode('utf-8', 'replace')[:200]}
        except Exception:
            time.sleep(5)
    return {'__err': 'retry'}


def patch(path, data):
    """PATCH 一个资源（目前用于 /submissions/<id> 置 deprecated）。"""
    body = json.dumps(data, ensure_ascii=False).encode('utf-8')
    h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
         'Content-Type': 'application/json'}
    r = urllib.request.urlopen(urllib.request.Request(
        BASE + path, headers=h, data=body, method='PATCH'), timeout=120)
    return json.loads(r.read().decode('utf-8', 'replace'))


def active_entry(tid):
    """分解树里当前**生效**的那份 sketch entry。返回 (submission_id, children)。

    分解树里可能并存多份已接受 sketch 的 children：
      * 未 deprecated 的那份才是这个 link 现在的义务；
      * 已撤旧（deprecated）的那份，children 仍会显示在树里，但不再算义务。
    多份都未 deprecated 时（换 sketch 的过渡窗口）取最新提交的那份。
    """
    try:
        r = g('/theorems/%s/decompositions' % tid)
    except Exception:
        return None, []
    best = None
    for e in (r.get('decompositions') or []):
        if e.get('deprecated_at'):
            continue
        kids = [c for c in (e.get('children') or []) if c.get('theorem_name')]
        if not kids:
            continue
        key = (str(e.get('created_at') or ''), len(kids))
        if best is None or key > best[0]:
            best = (key, e.get('submission_id'), kids)
    if best is None:
        return None, []
    return best[1], best[2]


def active_children(tid):
    """当前生效的那份 sketch 的 chunk 子节点。"""
    return active_entry(tid)[1]


def post(path, data):
    body = json.dumps(data, ensure_ascii=False).encode('utf-8')
    h = {'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
         'Content-Type': 'application/json'}
    r = urllib.request.urlopen(urllib.request.Request(
        BASE + path, headers=h, data=body, method='POST'), timeout=120)
    return json.loads(r.read().decode('utf-8', 'replace'))


def submit_solution(tid, solfile, expl):
    """multipart 上传 solution，返回 (submission_id, status)。"""
    import uuid
    bnd = '----wb' + uuid.uuid4().hex
    body = []
    for k, v in (('theorem_id', tid), ('proof_type', 'prove'), ('explanation', expl)):
        body.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n'
                     % (bnd, k, v)).encode())
    body.append(('--%s\r\nContent-Disposition: form-data; name="file"; filename="solution.lean"\r\n'
                 'Content-Type: text/plain\r\n\r\n' % bnd).encode())
    body.append(open(solfile, 'rb').read())
    body.append(('\r\n--%s--\r\n' % bnd).encode())
    data = b''.join(body)
    for attempt in range(3):
        req = urllib.request.Request(BASE + '/verify', data=data, method='POST', headers={
            'User-Agent': 'x', 'Authorization': 'Bearer ' + token(),
            'Content-Type': 'multipart/form-data; boundary=' + bnd})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=180).read().decode('utf-8', 'replace'))
            return r.get('submission_id'), r.get('status')
        except urllib.error.HTTPError as e:
            txt = e.read().decode('utf-8', 'replace')[:200]
            if e.code == 401 and attempt < 2:
                globals()['_token'] = None
                continue
            return None, 'HTTP%d:%s' % (e.code, txt)
        except Exception as e:
            import time as _t
            _t.sleep(5)
    return None, 'retry exhausted'
