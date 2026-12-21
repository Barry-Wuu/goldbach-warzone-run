# -*- coding: utf-8 -*-
"""把 emitter 产出的 20 块 solution 转成「含证明的 definition」。

注意: import 必须留在文件最前，所以 namespace 插在 import/set_option 之后。
"""
import io, os, subprocess, sys

WD = '/workspace/warzone_ci/'
B0 = int(sys.argv[1]); NB = int(sys.argv[2]); NAME = sys.argv[3]; OUT = sys.argv[4]
TPL = sys.argv[5] if len(sys.argv) > 5 else 'p2m_tpl_ext6.lean'

env = dict(os.environ)
env['P2M_NB'] = str(NB)
env['P2M_TPL'] = TPL
env['P2M_IMPORT_FRAMEWORK'] = 'RSFrame_lib'
env['P2M_RUN5'] = '1'
p = subprocess.run([sys.executable, 'emit_cover20_tight_idx.py', str(B0)], cwd=WD,
                   env=env, capture_output=True, text=True)
print(p.stdout.strip()[-200:])
if p.returncode != 0:
    print('EMITTER FAILED', p.stderr[-2000:]); sys.exit(1)

sol = io.open(WD + 'p2m_sol_chunk_%d.lean' % B0, encoding='utf-8').read()
assert 'theorem solution ' in sol, 'no theorem solution'
sol = sol.replace('theorem solution ', 'theorem chunk_%d ' % B0, 1)

lines = sol.split(chr(10))
head, rest = [], []
for ln in lines:
    if not rest and (ln.startswith('import ') or ln.startswith('set_option ')):
        head.append(ln)
    else:
        rest.append(ln)
body = chr(10).join(head + [''] + ['namespace ' + NAME] + rest +
                    ['end ' + NAME]) + chr(10)
io.open(OUT, 'w', encoding='utf-8').write(body)
nb = len(body.encode())
print('%s: bytes=%d (%.1f KB) margin=%d' % (OUT, nb, nb / 1024, 1048576 - nb))
