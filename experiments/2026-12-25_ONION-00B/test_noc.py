#!/usr/bin/env python3
"""run_noc.py на выдуманном хранилище: файлы на C исчезают и из размера, и из правок, остальное не меняется. Код выхода 1 - не сошлось."""
import json, lzma, os, subprocess, sys, tempfile
D = os.path.dirname(os.path.abspath(__file__)); W = tempfile.mkdtemp(); S = os.path.join(W, 'src'); E = dict(os.environ, GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL='a@a', GIT_COMMITTER_NAME='a', GIT_COMMITTER_EMAIL='a@a')
def git(*a, when=None): subprocess.run(['git', '-C', S, *a], check=True, capture_output=True, env=dict(E, **({'GIT_AUTHOR_DATE': when, 'GIT_COMMITTER_DATE': when} if when else {})))
def put(p, n, w): os.makedirs(os.path.dirname(os.path.join(S, p)), exist_ok=True); open(os.path.join(S, p), 'w').write(''.join(f'{w} {i}\n' for i in range(n)))
os.makedirs(S); subprocess.run(['git', 'init', '-q', '-b', 'main', S], check=True, env=E)
put('app/src/main/java/a/A.kt', 700, 'val x'); put('app/src/main/jni/lib/b.c', 5000, 'int y'); git('add', '-A'); git('commit', '-qm', '1', when='2023-06-01T00:00:00Z')
put('app/src/main/java/a/B.kt', 30, 'val z'); put('app/src/main/jni/lib/c.cpp', 900, 'int q'); git('add', '-A'); git('commit', '-qm', '2', when='2024-06-01T00:00:00Z')
L = os.path.join(W, 'l.json'); json.dump([dict(id='p', n=0, url='file://' + S, род='android', наборы=['x'], назначения=['x'], живая=True)], open(L, 'w')); bad = 0
for name, want in (('run_shard.py', (5700, 930)), ('run_noc.py', (700, 30))):
    O = tempfile.mkdtemp(); q = subprocess.run([sys.executable, os.path.join(D, name), O, L, '0', '1', '5'], capture_output=True, text=True); r = json.loads(lzma.open(os.path.join(O, 'programs_00.json.xz')).read())[0]
    got = (r['L0']['own'], sum(c[1] for c in r['commits'])) if not r.get('err') else r['err']; ok = got == want; bad += not ok; print('да ' if ok else 'НЕ ', name, got, 'ждали', want)
sys.exit(bool(bad))
