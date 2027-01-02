"""Раунд MAIN 2. Первый шаг очереди — слияние. Проверяю слова «сталкиваются 18 файлов; код и данные опытов не пересекаются; C-130…C-135 заняты разным содержанием».
Способ другой, чем у автора: не пробное слияние, а попарный трёхсторонний разбор каждого файла, который меняли в двух и более ветках (git merge-file на временных копиях).
Порядок слияний не воспроизводится, поэтому число — для сверки, а не точное. В репозитории ничего не меняется. Запуск из корня: python3 -B <этот файл> ВРЕМЕННАЯ_ПАПКА"""
import collections, itertools, json, os, subprocess, sys
TMP = sys.argv[1]; os.makedirs(TMP, exist_ok=True)
def g(*a, raw=False):
    r = subprocess.run(['git', '--no-optional-locks', *a], capture_output=True, check=True).stdout
    return r if raw else r.decode('utf-8', 'replace')
B = {n: ('origin/claude/' + n) for n in ('practical-pasteur-86vf4h', 'zealous-carson-87we1s', 'pensive-albattani-hzfvhj', 'upbeat-dirac-0t7vu0', 'nice-mayer-hnhuq8', 'rattle-translate', 'nice-heisenberg-gh62kj')}
B['эта ветка'] = 'ed840ab7'; B['main'] = 'origin/main'
print('Ветки Claude и коммиты сверх main:')
for r in g('for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin').split():
    if r in ('origin', 'origin/HEAD'): continue
    n = int(g('rev-list', '--count', 'origin/main..' + r))
    if n: print('  %-46s %4d %s' % (r, n, '' if r in B.values() or 'pensive-franklin' in r else '<- в таблице слияния нет'))
def tree(r): return {l.split('\t', 1)[1]: l.split()[2] for l in g('-c', 'core.quotepath=off', 'ls-tree', '-r', r).splitlines()}
T = {n: tree(r) for n, r in B.items()}
hard, soft = collections.defaultdict(list), collections.defaultdict(list)
for x, y in itertools.combinations(B, 2):
    mb = g('merge-base', B[x], B[y]).strip(); M = tree(mb)
    for f in set(T[x]) | set(T[y]):
        a, b, o = T[x].get(f), T[y].get(f), M.get(f)
        if a == b or a == o or b == o: continue
        if a is None or b is None: hard[f].append((x, y, 'удалён и изменён')); continue
        p = []
        for k, h in (('a', a), ('o', o), ('b', b)):
            q = os.path.join(TMP, k); open(q, 'wb').write(g('cat-file', 'blob', h, raw=True) if h else b''); p.append(q)
        rc = subprocess.run(['git', 'merge-file', '-p', *p], capture_output=True).returncode
        (hard if rc else soft)[f].append((x, y, rc))
print('\nФайлы, где хотя бы одна пара веток сталкивается: %d' % len(hard))
for f in sorted(hard): print('  %-58s пар %d' % (f, len(hard[f])))
only = sorted(set(soft) - set(hard))
print('Меняли в двух ветках, но сливается без столкновения: %d %s' % (len(only), only[:12]))
print('\nНомера утверждений с разным текстом в разных ветках:')
C = collections.defaultdict(dict)
for n, r in B.items():
    for l in g('show', r + ':claims.jsonl').splitlines():
        if l.strip():
            d = json.loads(l)
            if d.get('op') == 'add': C[d['id']][n] = d['text'][:60]
for k in sorted(C):
    if len(set(C[k].values())) > 1: print('  ', k, '; '.join('%s: %s…' % (n, t) for n, t in C[k].items()))
import re
E = collections.defaultdict(dict)
for n, r in B.items():
    for m in re.finditer(r'(?m)^## ?№ ?(\d+)[^\n]*', g('show', r + ':journal/ERRORS.md')): E[int(m.group(1))].setdefault(m.group(0).strip()[:90], []).append(n)
bad = {k: v for k, v in E.items() if len(v) > 1}
print('\nНомера ERRORS с разным заголовком в разных ветках: %d' % len(bad))
for k in sorted(bad): print('  №', k, '; '.join('%s: %s' % (','.join(n), t) for t, n in bad[k].items()))
