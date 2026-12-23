#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""实测每个 Kaggle 账号同时可运行的 batch CPU 会话上限（= 可用核数 / 4）。

原理：Kaggle 在超出并发上限时会报
  "Maximum batch CPU session count of N reached"
其中 N 即该账号的真实并发上限。逐个 push 极简探测 kernel（只 sleep，不占算力），
成功数即上限 N；测完立刻 delete 释放名额，避免占用真实 worker 的会话配额。

用法（CI 里三 token 都在环境变量）：
  KAGGLE_TOKEN=... KAGGLE_TOKEN_0=... KAGGLE_TOKEN_1=... \
      python3 p2m_kaggle_probe.py [--write]

输出 JSON 到 stdout；--write 时更新 kaggle_fleet/account_caps.json 的 accounts 字段。
"""
import argparse, json, os, re, subprocess, sys, tempfile, time

WD = os.path.dirname(os.path.abspath(__file__))
CAPS_FILE = os.path.join(WD, 'kaggle_fleet', 'account_caps.json')
ACCOUNTS = [('wubarry', 'KAGGLE_TOKEN'),
            ('barrywuqq0', 'KAGGLE_TOKEN_0'),
            ('barrywuqq1', 'KAGGLE_TOKEN_1')]
MAX_CAP = 5          # Kaggle batch CPU 常规上限
LIMIT_RE = re.compile(r'Maximum batch CPU session count of (\d+) reached', re.I)
BLOCK_RE = re.compile(r'account is too new|too new to run|not verified|permission denied', re.I)

NB = {
    "cells": [{"cell_type": "code", "execution_count": None, "metadata": {},
               "outputs": [], "source": ["import time\ntime.sleep(600)\n"]}],
    "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                 "language_info": {"name": "python"}},
    "nbformat": 4, "nbformat_minor": 5,
}


def log(*a):
    print('[kaggle-probe %s]' % time.strftime('%H:%M:%S'), *a, flush=True)


def _cli(owner, token, *args, timeout=120):
    env = os.environ.copy()
    env['KAGGLE_API_TOKEN'] = token
    return subprocess.run([sys.executable, '-m', 'kaggle'] + list(args),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=env, timeout=timeout)


def probe_account(owner, token, tag):
    """返回 (cap, note)。cap=0 表示账号被封禁/太新。"""
    cap = 0
    note = ''
    launched = []
    with tempfile.TemporaryDirectory(prefix='p8probe_') as td:
        for i in range(1, MAX_CAP + 1):
            slug = '%s/p8-cap-probe-%s-%d' % (owner, tag, i)
            os.makedirs(td, exist_ok=True)
            json.dump(NB, open(os.path.join(td, 'probe.ipynb'), 'w'))
            json.dump({"id": slug, "title": "cap probe %s %s" % (owner, i),
                       "code_file": "probe.ipynb", "language": "python",
                       "kernel_type": "notebook", "is_private": True,
                       "enable_gpu": False, "enable_tpu": False, "enable_internet": False},
                      open(os.path.join(td, 'kernel-metadata.json'), 'w'))
            r = _cli(owner, token, 'kernels', 'push', '-p', td, '-t', '300')
            out = r.stdout.decode('utf-8', 'replace')
            if r.returncode == 0:
                cap = i
                launched.append(slug)
                log('%s probe #%d ok' % (owner, i))
                continue
            m = LIMIT_RE.search(out)
            if m:
                # 报错里直接给出上限 N；与已成功数取一致值
                cap = int(m.group(1))
                note = 'limit says %d' % cap
                log('%s probe #%d hit limit: %s' % (owner, i, note))
                break
            if BLOCK_RE.search(out):
                cap = 0
                note = 'account blocked: ' + out.strip()[-120:]
                log('%s probe blocked: %s' % (owner, note))
                break
            # 瞬时 429 / 网络抖动：重试一次该序号
            time.sleep(8)
            r = _cli(owner, token, 'kernels', 'push', '-p', td, '-t', '300')
            out = r.stdout.decode('utf-8', 'replace')
            if r.returncode == 0:
                cap = i
                launched.append(slug)
                log('%s probe #%d ok (retry)' % (owner, i))
                continue
            m = LIMIT_RE.search(out)
            if m:
                cap = int(m.group(1))
                note = 'limit says %d' % cap
                break
            note = 'probe #%d failed: %s' % (i, out.strip()[-140:])
            log('%s %s' % (owner, note))
            break
        # 清理探测 kernel，释放会话名额
        for slug in launched:
            try:
                _cli(owner, token, 'kernels', 'delete', '-y', slug, timeout=90)
            except Exception as e:
                log('%s delete %s err %r' % (owner, slug, e))
    return cap, note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true', help='更新 account_caps.json')
    ap.add_argument('--only', default='', help='仅测指定账号名（逗号分隔）')
    a = ap.parse_args()
    tag = time.strftime('%m%d%H%M%S')
    only = set(x.strip() for x in a.only.split(',') if x.strip())
    caps = {}
    if os.path.exists(CAPS_FILE):
        caps = json.load(open(CAPS_FILE, encoding='utf-8'))
    accounts = dict(caps.get('accounts', {}))
    for owner, token_env in ACCOUNTS:
        if only and owner not in only:
            continue
        tok = os.environ.get(token_env, '').strip()
        if not tok:
            log('%s 无 %s，跳过' % (owner, token_env))
            continue
        cap, note = probe_account(owner, tok, tag)
        accounts[owner] = cap
        log('==> %s cap=%d (%s)' % (owner, cap, note or 'probed'))
    nshard = sum(accounts.values())
    cores = nshard * caps.get('cores_per_session', 4)
    result = {'accounts': accounts, 'nshard': nshard,
              'kaggle_cores': cores, 'total_cores_with_gh20': cores + 20}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if a.write:
        caps['accounts'] = accounts
        caps['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        caps['basis'] = 'probed by p2m_kaggle_probe.py (concurrent batch CPU session limit per account)'
        json.dump(caps, open(CAPS_FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
        log('updated', CAPS_FILE)
    return 0


if __name__ == '__main__':
    sys.exit(main())
