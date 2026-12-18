#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""证据清单（evidence manifest）与受信模块索引（trusted module index）生成器。

对标 goldbach.tech 的两件机制：

* 证据清单 —— ACCEPTED 的证明携带 rests_on / defs 两个 {module, sha256} 数组，
  记录该证明所依赖的模块源文件哈希；依赖一变，结论就可见地失效。
  他们的检查器在通过时打印一行
      MANIFEST {"rests_on":[{"module","sha256"}...],"defs":[{"module","sha256"}...]}
  见 HELPMEEADICE/goldbach-proofs 的 tools/check-lean.mjs（Apache-2.0）。

* 受信模块索引 —— 扁平 JSON，键为模块全名，值为 64 位小写 sha-256，
  等价于「可 import 的已验真证书集合」。他们托管在
  https://www.goldbach.tech/verified-imports.json。

本仓库的扩展：清单里额外记录 Prove2Me 侧的证明身份
（theorem_name / theorem_id / submission_id / status），
于是每个证书都能回溯到平台上一次具体提交，而不是一个孤立的哈希。

产物：
  evidence_manifest.json   证据清单（本文件）
  verified_modules.json    受信模块索引（与 goldbach.tech 同形）

用法：
  python p2m_manifest.py build
  python p2m_manifest.py record --artifact FILE --theorem-name NAME
                               --submission-id SID --status ACCEPTED
  python p2m_manifest.py show
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
import time

WD = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(WD, 'p2m_config.json')
REGISTRY = os.path.join(WD, 'evidence_registry.json')
MANIFEST = os.path.join(WD, 'evidence_manifest.json')
INDEX = os.path.join(WD, 'verified_modules.json')
DEFROOT = os.path.join(WD, 'definition_root.json')
DEFSRC = os.path.join(WD, 'Definitions', 'Def_GoldbachSieve.lean')

# 产物角色 -> 文件通配。生成器也被收录：证书的可复现性依赖生成器，
# 生成器变了，证书就未必还是同一份字节。
ARTIFACT_PATTERNS = [
    ('definition_root', 'Definitions/*.lean'),
    ('template', 'p2m_tpl_*.lean'),
    ('chunk_certificate', 'p2m_sol_chunk_*.lean'),
    ('parent_proof', 'p2m_parent_*.lean'),
    ('generator', 'p2m_*.py'),
    ('generator', 'emit_*.py'),
    ('generator', 'verify_sol.py'),
]

SELF = ('p2m_manifest.py', 'p2m_manifest_check.py', 'p2m_goldbach_guard.py')


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, 'rb') as f:
        return sha256_bytes(f.read())


def load(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def save(path, obj):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write(chr(10))


def lean_imports(text):
    """读 Lean 文件顶部的 import 头（遇到第一行非 import 就停）。"""
    out = []
    for line in text.split(chr(10)):
        line = line.rstrip(chr(13))
        if not line.strip():
            continue
        m = re.match(r'^import ([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)*)\s*$', line)
        if not m:
            break
        out.append(m.group(1))
    return out


def discover():
    found = {}
    for role, pat in ARTIFACT_PATTERNS:
        for p in sorted(glob.glob(os.path.join(WD, pat))):
            name = os.path.relpath(p, WD).replace(os.sep, '/')
            if os.path.basename(p) in SELF:
                continue
            found.setdefault(name, role)
    return found


def defs_of(cfg):
    """定义根：平台侧 Definitions 与钉死的 Mathlib。

    平台把定义根的源码公开了（GET /definitions/<id> 返回完整 Lean 源码），
    我们逐字节 vendored 到 Definitions/Def_GoldbachSieve.lean，于是 defs 数组
    可以带真实 sha256 —— 与 goldbach.tech 的 defs 语义（定义根里每个模块的
    源文件哈希）对齐。Mathlib 是平台钉版的第三方件，拿不到字节，只能记 pin。
    """
    rev = cfg.get('mathlib_rev', '')
    meta = load(DEFROOT, {}) or {}
    out = []
    for d in cfg.get('definitions_root', []):
        e = {'module': d}
        if os.path.isfile(DEFSRC):
            e['sha256'] = sha256_file(DEFSRC)
            e['vendored_path'] = os.path.relpath(DEFSRC, WD).replace(os.sep, '/')
        else:
            e['sha256'] = None
        if meta.get('definition_id'):
            e['definition_id'] = meta['definition_id']
        e['pin'] = {'source': 'prove2me', 'mathlib_rev': rev}
        out.append(e)
    out.append({'module': 'Mathlib', 'sha256': None,
                'pin': {'source': 'prove2me', 'mathlib_rev': rev}})
    return out


def module_name_for(name, role, plat):
    """受信模块索引的键 = 模块全名。"""
    if role == 'template':
        return 'Warzone.' + name[:-5]
    tn = (plat or {}).get('theorem_name')
    if tn:
        return 'Theorems.Thm_' + tn.replace('.', '_')
    return name[:-5]


def build():
    cfg = load(CONFIG, {}) or {}
    reg = (load(REGISTRY, {}) or {}).get('artifacts', {})
    defs = defs_of(cfg)
    arts = []
    index = {}
    for name, role in sorted(discover().items()):
        path = os.path.join(WD, name)
        with open(path, 'rb') as f:
            raw = f.read()
        text = raw.decode('utf-8', 'replace')
        imports = lean_imports(text) if name.endswith('.lean') else []
        rests = []
        for mod in imports:
            local = os.path.join(WD, mod.replace('.', os.sep) + '.lean')
            if os.path.isfile(local):
                rests.append({'module': mod, 'sha256': sha256_file(local)})
        entry = {
            'path': name,
            'role': role,
            'sha256': sha256_bytes(raw),
            'bytes': len(raw),
            'imports': imports,
            'rests_on': rests,
            'defs': defs,
        }
        plat = reg.get(name)
        if plat:
            entry['platform'] = plat
        arts.append(entry)
        if role in ('template', 'chunk_certificate', 'parent_proof'):
            index[module_name_for(name, role, plat)] = entry['sha256']
        elif role == 'definition_root':
            index['Definitions.' + name.split('/')[-1][:-5]] = entry['sha256']
    # 定义根本身也是可 import 的模块，一并进受信索引
    if os.path.isfile(DEFSRC):
        index['Definitions.Def_GoldbachSieve'] = sha256_file(DEFSRC)
    manifest = {
        'schema': 'p2m-evidence-manifest/1',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'platform': {
            'name': cfg.get('platform'),
            'api_base': cfg.get('api_base'),
            'mathlib_rev': cfg.get('mathlib_rev'),
            'file_size_limit_bytes': cfg.get('file_size_limit_bytes'),
        },
        'artifacts': arts,
    }
    save(MANIFEST, manifest)
    save(INDEX, index)
    print('artifacts=%d indexed_modules=%d' % (len(arts), len(index)))
    return 0


def record(args):
    reg = load(REGISTRY, {}) or {}
    reg.setdefault('artifacts', {})
    rec = reg['artifacts'].setdefault(args.artifact, {})
    if args.theorem_name:
        rec['theorem_name'] = args.theorem_name
    if args.submission_id:
        rec['submission_id'] = args.submission_id
    if args.status:
        rec['status'] = args.status
    if args.theorem_id:
        rec['theorem_id'] = args.theorem_id
    if args.note:
        rec['note'] = args.note
    save(REGISTRY, reg)
    print('recorded %s -> %s' % (args.artifact, json.dumps(rec, ensure_ascii=False)))
    return 0


def show():
    idx = load(INDEX, {}) or {}
    man = load(MANIFEST, {}) or {}
    print('schema: %s  generated_at: %s' % (man.get('schema'), man.get('generated_at')))
    print('trusted modules (%d):' % len(idx))
    for k in sorted(idx):
        print('  %-72s %s' % (k, idx[k][:16]))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['build', 'record', 'show'])
    ap.add_argument('--artifact')
    ap.add_argument('--theorem-name')
    ap.add_argument('--theorem-id')
    ap.add_argument('--submission-id')
    ap.add_argument('--status')
    ap.add_argument('--note')
    a = ap.parse_args()
    if a.cmd == 'build':
        return build()
    if a.cmd == 'record':
        if not a.artifact:
            ap.error('record 需要 --artifact')
        return record(a)
    return show()


if __name__ == '__main__':
    sys.exit(main())
