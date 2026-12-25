#!/usr/bin/env python3
"""ONION-00B: сверка recount.py на выдуманных хранилищах: на верной записи сходится, испорченную ловит."""
import os, random, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hist as H, recount as Q
T = tempfile.mkdtemp(); ENV = dict(H.env(), **{f'GIT_{a}_{b}': 'x' for a in ('AUTHOR', 'COMMITTER') for b in ('NAME', 'EMAIL')}); n = 0
def eq(a, b, what):
    global n
    if a != b: print('НЕ СОШЛОСЬ:', what, '\n  вышло ', a, '\n  должно', b); sys.exit(1)
    n += 1
def g(d, *a, date=None): return subprocess.run(['git', '-C', d, *a], check=True, capture_output=True, env=dict(ENV, **({f'GIT_{k}_DATE': date + 'T12:00:00Z' for k in ('AUTHOR', 'COMMITTER')} if date else {}))).stdout.decode()
def put(d, p, t): q = os.path.join(d, p); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'w').write(t)
def save(d, date, msg='x'): g(d, 'add', '-A'); g(d, 'commit', '-q', '--allow-empty', '-m', msg, date=date)
def make(name, seed):
    """история со слияниями, переездами, ветвью без итога, пустыми строками, русским именем, ссылкой и файлами не кода"""
    r = random.Random(seed); d = os.path.join(T, name); os.makedirs(d); g(d, 'init', '-q', '-b', 'main'); code = lambda k: ''.join(f'x{r.randrange(9 ** 6)} = {j}\n' + ('\n' if r.random() < .2 else '') for j in range(k))
    for i in range(4): put(d, f'src/a{i}.py', code(30))
    put(d, 'src/файл "в кавычках".py', code(5)); put(d, 'tests/test_a.py', code(9)); put(d, 'README.md', code(9)); put(d, 'vendor/v.c', 'a;\n\nb;\nc;\n'); put(d, 'gen/g.py', 'x = 1\n'); put(d, 'docs/d.py', 'x = 1\ny = 2\n'); os.symlink('a0.py', os.path.join(d, 'src/link.py')); save(d, '2023-10-01'); m = 0
    for k in range(12):
        day = f'{2024 + k // 6}-{1 + 2 * (k % 6):02d}-10'; f = f'src/a{r.randrange(4)}.py'
        if k % 4 == 1:                                         # ветвь, итог которой сняли при слиянии
            g(d, 'checkout', '-q', '-b', f'b{k}'); put(d, f'src/b{k}.py', code(7)); save(d, day); g(d, 'checkout', '-q', 'main'); put(d, 'src/a0.py', open(os.path.join(d, 'src/a0.py')).read() + code(3)); save(d, day); g(d, 'merge', '-q', '-s', 'ours', '-m', 'm', f'b{k}', date=day)
        elif k == 6: g(d, 'mv', 'src/a3.py', 'src/c3.py'); put(d, 'src/c3.py', open(os.path.join(d, 'src/c3.py')).read() + code(2)); save(d, day); put(d, 'src/a3.py', code(4)); save(d, day)
        elif k == 3: put(d, 'vendor/v.c', 'a;\n\nb;\nc;\nd;\n\ne;\n'); put(d, 'gen/g.py', 'y = 1\nz = 2\nw = 3\nv = 4\n'); save(d, day)
        elif k == 4: put(d, f, ''.join('\n' if i % 5 == 2 else l for i, l in enumerate(open(os.path.join(d, f))))); save(d, day)      # строки заменены пустыми
        elif k == 10: put(d, 'src/файл "в кавычках".py', code(8)); save(d, day)
        elif k == 8: os.remove(os.path.join(d, 'src/a2.py')); save(d, day); put(d, 'src/a2.py', code(6)); save(d, day)
        else: put(d, f, ''.join(l for l in open(os.path.join(d, f)) if r.random() > .1) + code(r.randrange(1, 9))); save(d, day)
    return 'file://' + d
W = tempfile.mkdtemp(); rec = lambda u: dict(kind='cli', n=1, id='x', url=u, **{k: v for k, v in H.history(bare(u)).items()})
def bare(u): q = tempfile.mkdtemp(); H.clone(u, os.path.join(q, 'r')); return os.path.join(q, 'r')
for s in range(3):
    u = make(f'm{s}', s); r = rec(u); o = Q.one(r, W); eq((Q.wrong(o), o['размер'], o['строк'], o['правок'], o['границы']), ([], o['размер2'], o['строк2'], o['правок2'], (True, True)), 'верная запись сходится'); eq(o['строк'] > 40, True, 'в истории есть что считать'); eq((o['вне'], o['крупнейшее_вне']), (dict(vendor=[3, 2], gen=[1, 4], docs=[2, 0], test=[9, 0]), [['gen', 'gen/g.py', 1, 4], ['vendor', 'vendor/v.c', 3, 2], ['docs', 'docs/d.py', 2, 0]]), 'что осталось вне счёта')
c = [list(x) for x in r['commits']]; k = max(range(len(c)), key=lambda i: c[i][1]); eq(Q.wrong(Q.one(dict(r, commits=c[:k] + c[k + 1:]), W)), ['строки'], 'пропущенная правка поймана')
eq(Q.wrong(Q.one(dict(r, L0=dict(own=r['L0']['own'] + 5)), W)), ['размер'], 'неверный размер пойман'); eq(Q.wrong(Q.one(dict(r, base=g(bare(u), 'rev-list', '--first-parent', 'HEAD').split()[3]), W))[-1], 'границы', 'сдвинутая граница поймана')
eq(Q.wrong(Q.one(dict(r, сбитых_дат=1, base=r['head'], L0=dict(own=Q.one(dict(r, base=r['head']), W)['размер2']), commits=[]), W)), [], 'у программы со сбитыми датами граница не сверяется'); eq(Q.wrong(Q.one(r, W, 'file:///нет/такого')), ['не пересчитана'], 'исчезнувшее хранилище названо')
eq(Q.wrong(Q.one(dict(r, чужая_история=1, commits=[]), W)), [], 'строки программы с чужой историей не сверяются')
R = [dict(kind=k, n=i, id=f'{k}{i}', commits=[[0, i]], окно_лет=3 if i % 10 else 2) for k in ('android', 'cli') for i in range(300)] + [dict(kind='cli', n=900, id='z', err='сбой')]; P = Q.choose(R); top = {(k, f'{k}{i}') for k in ('android', 'cli') for i in range(256, 300) if i % 10}
eq((len({(p['kind'], p['id']) for p in P}) == len(P), 180 < len(P) <= 200, top <= {(p['kind'], p['id']) for p in P}, all(p['окно_лет'] == 3 for p in P)), (True, True, True, True), 'взяты 120 случайных и по 40 самых тяжёлых')
print('всё сошлось:', n, 'сверок')
