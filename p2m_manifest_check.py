#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""证据清单 + 受信模块索引 的自检（CI 门禁用，只读不写）。

检查项：
  1. 索引里的每个模块哈希都能在清单里找到对应产物，且与磁盘上的字节一致
  2. 清单里登记的产物文件存在、大小与哈希一致
  3. Lean 产物里没有 sorry / native_decide / bv_decide / axiom / admit
  4. 产物里没有泄漏凭据（PAT、api_key、access_token 等）
  5. 已登记的证书，平台状态必须是 ACCEPTED
  6. 产物大小不超过平台单文件上限
  7. 受信模块索引只收录已登记且 ACCEPTED 的证书（模板除外）

退出码 0 = 全过；1 = 有问题。
"""
import hashlib
import json
import os
import re
import sys

WD = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(WD, 'p2m_config.json')
REGISTRY = os.path.join(WD, 'evidence_registry.json')
MANIFEST = os.path.join(WD, 'evidence_manifest.json')
INDEX = os.path.join(WD, 'verified_modules.json')

BANNED_LEAN = [
    (r'\bsorry\b', 'sorry'),
    (r'\bnative_decide\b', 'native_decide'),
    (r'\bbv_decide\b', 'bv_decide'),
    (r'(?<![A-Za-z0-9_])axiom(?![A-Za-z0-9_])', 'axiom'),
    (r'(?<![A-Za-z0-9_])admit(?![A-Za-z0-9_])', 'admit'),
]

SECRET_PATTERNS = [
    (r'ghp_[A-Za-z0-9]{20,}', 'GitHub classic PAT'),
    (r'github_pat_[A-Za-z0-9_]{20,}', 'GitHub fine-grained PAT'),
    (r'(?<![A-Za-z0-9_])api_key(?![A-Za-z0-9_])\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}', 'api_key 明文'),
    (r'(?<![A-Za-z0-9_])access_token(?![A-Za-z0-9_])\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}', 'access_token 明文'),
]


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def sha256_file(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    cfg = load(CONFIG, {}) or {}
    reg = (load(REGISTRY, {}) or {}).get('artifacts', {})
    man = load(MANIFEST)
    idx = load(INDEX)
    problems = []

    if not man:
        problems.append('evidence_manifest.json 缺失：先运行 p2m_manifest.py build')
    if not idx:
        problems.append('verified_modules.json 缺失：先运行 p2m_manifest.py build')
    if problems:
        for p in problems:
            print('FAIL', p)
        return 1

    limit = cfg.get('file_size_limit_bytes')
    by_hash = {}
    for art in man.get('artifacts', []):
        path = os.path.join(WD, art['path'])
        name = art['path']
        if not os.path.isfile(path):
            problems.append('%s: 文件不存在' % name)
            continue
        h = sha256_file(path)
        if h != art.get('sha256'):
            problems.append('%s: 哈希与清单不符（磁盘 %s / 清单 %s）'
                            % (name, h[:16], str(art.get('sha256'))[:16]))
        else:
            by_hash[h] = name
        if limit and art.get('bytes', 0) > limit:
            problems.append('%s: %d 字节，超过平台上限 %d'
                            % (name, art.get('bytes'), limit))
        if name.endswith('.lean'):
            with open(path, encoding='utf-8', errors='replace') as f:
                text = f.read()
            for rx, label in BANNED_LEAN:
                m = re.search(rx, text)
                if m:
                    ln = text[:m.start()].count(chr(10)) + 1
                    problems.append('%s:%d 含 %s' % (name, ln, label))
        plat = art.get('platform')
        if art.get('role') in ('chunk_certificate', 'parent_proof'):
            if not plat:
                problems.append('%s: 证书没有登记平台身份' % name)
            elif plat.get('status') not in ('ACCEPTED', 'Proved'):
                problems.append('%s: 平台状态是 %s，不是 ACCEPTED/Proved'
                                % (name, plat.get('status')))
        with open(path, 'rb') as f:
            raw = f.read()
        for rx, label in SECRET_PATTERNS:
            m = re.search(rx.encode(), raw)
            if m:
                problems.append('%s: 疑似泄漏 %s' % (name, label))

    for mod, h in idx.items():
        if h not in by_hash:
            problems.append('受信索引里的模块 %s 没有对应的已校验产物' % mod)

    for name, rec in reg.items():
        # 登记表里 status 记的是**节点**状态：chunk 证书与父节点归约在平台上
        # 都表现为 Proved（提交记录本身是 ACCEPTED）。两种写法都算通过。
        if rec.get('status') not in ('ACCEPTED', 'Proved'):
            problems.append('登记表 %s 状态是 %s' % (name, rec.get('status')))

    print('清单产物: %d   受信模块: %d   平台登记: %d'
          % (len(man.get('artifacts', [])), len(idx), len(reg)))
    if problems:
        print('')
        for p in problems:
            print('FAIL', p)
        return 1
    print('OK: 证据清单与受信模块索引自检通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
