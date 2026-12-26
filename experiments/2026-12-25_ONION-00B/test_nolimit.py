#!/usr/bin/env python3
"""run_nolimit.py и nolimit_study.merge на выдуманных хранилищах, ответы посчитаны руками. Код выхода 1 - не сошлось."""
import json, lzma, os, subprocess, sys, tempfile
D = os.path.dirname(os.path.abspath(__file__)); W = tempfile.mkdtemp(); E = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL='a@a', GIT_COMMITTER_NAME='a', GIT_COMMITTER_EMAIL='a@a'); wide = 'x' * 400
def repo(name, *steps):
    S = os.path.join(W, name); os.makedirs(S); subprocess.run(['git', 'init', '-q', '-b', 'main', S], check=True, env=E)
    for when, files in steps:
        for p, L in files.items(): os.makedirs(os.path.dirname(os.path.join(S, p)), exist_ok=True); open(os.path.join(S, p), 'w').write('\n'.join(L) + '\n')
        for a in (['add', '-A'], ['commit', '-qm', when]): subprocess.run(['git', '-C', S, *a], check=True, capture_output=True, env=dict(E, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when))
    return 'file://' + S
v = lambda c, n, w='1': [f'val {c}{i} = "{w}"' for i in range(n)]; A, B, C = '2023-06-01T00:00:00Z', '2024-06-01T00:00:00Z', '2025-06-01T00:00:00Z'
U = {'a': repo('a', (A, {'app/A.kt': v('a', 600), 'app/Big.kt': v('b', 6000, wide)}), (B, {'app/Big.kt': v('b', 6000, wide) + v('n', 40)}), (C, {'app/A.kt': v('a', 600) + v('z', 7)})),   # большой с начала, в окне меняли
     'c': repo('c', (A, {'app/A.kt': v('a', 600), 'app/Grow.kt': v('g', 4000, wide)}), (B, {'app/Grow.kt': v('g', 4000, wide) + v('h', 1500, wide)})),                                    # перерос 2 МБ внутри окна
     'e': repo('e', (A, {'src/main.go': v('a', 600), 'src/all.go': v('b', 21000, 'x' * 100)}), (B, {'src/main.go': v('a', 600) + v('z', 5)})),                                           # командная строка: с большим файлом - больше 20 000
     'g': repo('g', (A, {'app/A.kt': v('a', 100), 'app/Big.kt': v('b', 6000, wide)}), (B, {'app/A.kt': v('a', 100) + v('z', 9)}))}                                                       # без большого - меньше 500 строк
L = os.path.join(W, 'l.json'); json.dump([dict(id=k, n=i, url=u, род='cli' if k == 'e' else 'android', наборы=['x'], назначения=['x'], живая=True) for i, (k, u) in enumerate(U.items())], open(L, 'w')); bad, got = 0, {}
for name in ('run_shard.py', 'run_nolimit.py'):
    O = tempfile.mkdtemp(); subprocess.run([sys.executable, os.path.join(D, name), O, L, '0', '1', '5'], capture_output=True, text=True, check=True); got[name] = json.loads(lzma.open(os.path.join(O, 'programs_00.json.xz')).read())
def check(name, x, y):
    global bad; ok = x == y; bad += not ok; print('да ' if ok else 'НЕ ', name, '' if ok else f'{x}, ждали {y}')
import analyze as Z, nolimit_study as N
s = lambda R: {r['id']: (r['L0']['own'], sum(c[1] for c in r.get('commits', ())), Z.status(r) or 'в разборе') for r in R}
small, wideq = 'меньше 500 строк в начале окна', 'больше 20000 строк в начале окна'
check('с пределом', s(got['run_shard.py']), {'a': (600, 7, 'в разборе'), 'c': (600, 0, 'в разборе'), 'e': (600, 5, 'в разборе'), 'g': (100, 0, small)})
check('без предела', s(got['run_nolimit.py']), {'a': (6600, 47, 'в разборе'), 'c': (4600, 1500, 'в разборе'), 'e': (21600, 0, wideq), 'g': (6100, 9, 'в разборе')})
R, ch = N.merge(got['run_shard.py'], got['run_nolimit.py'][:2]); check('замена двух из четырёх', s(R), {**s(got['run_shard.py']), **{k: x for k, x in s(got['run_nolimit.py']).items() if k in [r['id'] for r in got['run_nolimit.py'][:2]]}}); check('изменились обе', len(ch), 2)
print('сошлось' if not bad else 'НЕ СОШЛОСЬ'); sys.exit(bool(bad))
