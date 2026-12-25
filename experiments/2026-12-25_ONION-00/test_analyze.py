#!/usr/bin/env python3
"""ONION-00: проверка разбора на данных с известным ответом. Вызов: test_analyze.py [путь к analyze.py]
1) пример, посчитанный руками; 2) случайные данные против второго, наивного счёта (словари и множества, без numpy).
Код выхода 1 при любом расхождении."""
import collections, importlib.util, json, os, random, statistics as st, struct, sys, tempfile
import numpy as np
P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'analyze.py')
sp = importlib.util.spec_from_file_location('an', P); an = importlib.util.module_from_spec(sp); sys.dont_write_bytecode = True; sp.loader.exec_module(an)
ORG = {'_': 'x', 'сеть (HTTP)': {'OkHttp': ['okhttp3'], 'Ktor': ['io.ktor'], 'Volley': ['com.android.volley']}}
bad = []
def eq(name, got, want, tol=1e-4):
    ok = got == want if isinstance(want, (str, int, dict, list, tuple)) or want is None else abs(got - want) <= tol
    if not ok: bad.append(name); print(f'НЕ СОШЛОСЬ {name}: получено {got}, ждали {want}')

def build(wd, apps):
    """apps: [(id, [(класс, n, a, b)], [[имя.so, размер, crc]])]"""
    os.makedirs(os.path.join(wd, 'h'), exist_ok=True); rows = []
    for i, (aid, ms, so) in enumerate(apps):
        cl = sorted({m[0] for m in ms}); ix = {c: k for k, c in enumerate(cl)}
        open(os.path.join(wd, 'h', f'{i}.cls'), 'w').write(''.join(c + '\n' for c in cl))
        open(os.path.join(wd, 'h', f'{i}.bin'), 'wb').write(b''.join(struct.pack('<IIQQ', ix[c], n, a, b) for c, n, a, b in ms))
        rows.append(dict(id=aid, n=i, ok=True, license='MIT', native=so, dex_bytes=1000, apk_bytes=5000, res_bytes=1, assets_bytes=2, other_bytes=3, dex_parsed=[dict(classes=len(cl), methods=len(ms), units=sum(m[1] for m in ms))]))
    json.dump(rows + [dict(id='x.y', n=99, ok=False, error='нарочно')], open(os.path.join(wd, 'apps.json'), 'w'))

HAND = [('com.alpha.one', [('Lokhttp3/Foo;', 100, 1000, 100), ('Lokhttp3/Bar;', 300, 1010, 101), ('Lcom/alpha/one/M;', 300, 2000, 200)], [['libx.so', 10, 1], ['liby.so', 30, 2]]),
        ('com.alpha.two', [('Lcom/alpha/two/M;', 300, 2001, 200), ('Lcom/alpha/two/N;', 100, 2002, 201)], [['libz.so', 60, 7]]),
        ('org.beta.app', [('Lokhttp3/Foo;', 100, 1000, 100), ('Lokhttp3/Bar;', 300, 1010, 101), ('Lio/ktor/Z;', 300, 1020, 102), ('Lorg/beta/app/X;', 200, 3000, 300), ('Lorg/beta/app/X;', 10, 9, 999)], [['libx2.so', 10, 1]]),
        ('io.github.gamma.app', [('Lokhttp3/Foo;', 100, 1000, 100), ('Lio/github/gamma/Y;', 100, 3010, 301), ('Lio/github/gamma/Y;', 200, 3001, 300)], []),
        ('net.delta.app', [('La/b/C;', 100, 1001, 100), ('La/b/D;', 100, 4000, 400), ('Lj$/time/T;', 200, 5000, 500)], [])]
with tempfile.TemporaryDirectory() as wd:
    build(wd, HAND); R = an.run(wd, ORG, None, 50)
B = R['B']
# руками. Объём методов не короче 16: 700, 400, 900, 400, 400 -> 2800. Повтор в чужом семействе: 100+300; 0; 100+300+200; 100+200; 100 -> 1400
eq('разобрано', R['приложений_разобрано'], 5); eq('взято', R['приложений_взято'], 6); eq('семейств', R['семейств'], 4)
eq('единиц', B['единиц'], 2800); eq('повтор всего', B['доля_повтора_всего'], 1400 / 2800)
eq('повтор медиана', B['доля_повтора_в_приложении']['медиана'], 400 / 700); eq('повтор мин', B['доля_повтора_в_приложении']['мин'], 0.0); eq('повтор макс', B['доля_повтора_в_приложении']['макс'], 0.75)
# уникальное: 100, 101, 102, 200, 201, 300, 301, 400, 500 -> 100+300+300+300+100+200+100+100+200 = 1700
eq('уникального', B['уникального_всего'], 1700 / 2800); eq('короче T', B['доля_кода_короче_T'], 10 / 2810)
# A: у net.delta копия библиотеки собрана с другими именами: повтор 1300, уникального 1800; своё 200 (2000 и 2001) различаются: ещё +300; 300 (3000 и 3001) различаются: -400 повтора, +200
eq('A повтор', R['A']['доля_повтора_всего'], (1400 - 100 - 400) / 2800); eq('A уникального', R['A']['уникального_всего'], (1700 + 100 + 300 + 200) / 2800)
S = {k: v['всего'] for k, v in B['состав'].items()}
# okhttp3 в 4 семействах (с опознанной по отпечатку копией) -> общая: 100*4+300*2 = 1000; io.ktor и j$ — по одному семейству -> редкое 500; своё 300+400+200+300 = 1200; неопознанное 100
eq('состав', S, {'общие библиотеки': round(1000 / 2800, 4), 'своё': round(1200 / 2800, 4), 'редкое': round(500 / 2800, 4), 'неопознанное переименованное': round(100 / 2800, 4)})
eq('читаемых', B['читаемых_приложений'], 4); eq('повтор своего', B['своё_в_читаемых']['повтор_своего_всего'], 400 / 1200)
eq('органы', B['органы'], {'сеть (HTTP)': dict(реализаций_встретилось=2, доля_приложений_хоть_одна=0.4, доля_приложений_две_и_больше=0.2, по_реализациям={'OkHttp': 2, 'Ktor': 1})})
eq('машинный повтор', R['машинный_код']['точный_повтор_файлов'], 20 / 110); eq('T=8', R['чувствительность']['B, T=8']['единиц'], 2810); eq('T=32', R['чувствительность']['B, T=32']['единиц'], 2800)
for d, f, want in (('Lkotlin/x/Y;', 'a.b', ('kotlin', 0)), ('Lcom/google/android/material/b/C;', 'a.b', ('com.google.android.material', 0)), ('Lcom/google/gson/G;', 'a.b', ('com.google.gson', 0)), ('Lq0/a;', 'a.b', ('(переименовано)', 2)),
                   ('LX01;', 'a.b', ('(без пакета)', 2)), ('LMainActivity;', 'a.b', ('(без пакета)', 0)), ('Lrx/A;', 'a.b', ('rx', 0)), ('Lde/foo/bar/Z;', 'de.foo', ('(своё)', 1)), ('Lde/fooz/Z;', 'de.foo', ('de.fooz', 0)), ('Landroidx/room/util/D;', 'a.b', ('androidx.room', 0))):
    eq('place ' + d, an.place(d, f), want)
eq('family', [an.family(x) for x in ('io.github.a.b', 'Com.A.b.c', 'org.x')], ['io.github.a', 'com.a', 'org.x'])

# корень в двух семействах — ещё «редкое», в трёх — «общее»; переименованной копии имя даёт самый частый тёзка (org.three дважды против org.odd один раз)
TWO = [('com.a1.x', [('Lorg/three/A;', 100, 1, 50), ('Lorg/two/A;', 40, 2, 60)], []), ('com.b1.x', [('Lorg/three/A;', 100, 1, 50), ('Lorg/two/B;', 40, 3, 61)], []),
       ('com.c1.x', [('Lorg/three/C;', 100, 5, 52), ('Lcom/c1/x/O;', 20, 9, 70), ('Lorg/odd/A;', 100, 1, 50)], []), ('com.d1.x', [('La/a;', 100, 8, 50)], [])]
with tempfile.TemporaryDirectory() as wd: build(wd, TWO); R = an.run(wd, ORG, None, 5)
eq('состав 2', {k: v['всего'] for k, v in R['B']['состав'].items()}, {'общие библиотеки': round(400 / 600, 4), 'своё': round(20 / 600, 4), 'редкое': round(180 / 600, 4), 'неопознанное переименованное': 0.0})
eq('разные корни', R['B']['разные_корни_у_одного_отпечатка'], 1.0)

# второй способ на случайных данных
rng = random.Random(7); CL = ['Lokhttp3/A;', 'Lio/ktor/B;', 'Landroidx/room/C;', 'Lkotlin/D;', 'La/b/E;', 'Lq/F;', 'Lorg/rare/G;', None]
for trial in range(3):
    apps = []
    for i in range(14):
        aid = f"{rng.choice(['com', 'org'])}.f{rng.randrange(9)}.app{i}"; own = 'L' + '/'.join(an.family(aid).split('.')) + '/M;'
        ms = []
        for _ in range(120):
            b = rng.randrange(260); n = 5 + (b * 7919) % 90; c = CL[b % 8] if rng.random() < .8 else rng.choice(CL); ms.append((c or own, n, b * 10 + rng.randrange(2), b))
        apps.append((aid, ms, []))
    with tempfile.TemporaryDirectory() as wd: build(wd, apps); R = an.run(wd, ORG, None, 20)
    N = len(apps); T = 16; fam = [an.family(a[0]) for a in apps]; whoF, whoA = collections.defaultdict(set), collections.defaultdict(set); rootc = collections.defaultdict(collections.Counter)
    for i, (aid, ms, _) in enumerate(apps):
        for c, n, a, b in ms:
            if n >= T:
                whoF[b].add(fam[i]); whoA[b].add(i); r, k = an.place(c, fam[i])
                if k == 0: rootc[b][r] += 1
    sh, tot, dup, U = [], 0, 0, {}; comp = collections.Counter(); rootF = collections.defaultdict(set); org = [collections.Counter() for _ in apps]; od = on = 0; allroots = []
    for i, (aid, ms, _) in enumerate(apps):   # порядок корней — как их встречает разбор: по классам в алфавитном порядке
        for c in sorted({m[0] for m in ms}):
            r = an.place(c, fam[i])[0]
            if r not in allroots: allroots.append(r)
    fin = []
    for i, (aid, ms, _) in enumerate(apps):
        t = d = ren = o1 = o2 = 0
        for c, n, a, b in ms:
            if n < T: continue
            r, k = an.place(c, fam[i]); t += n; x = len(whoF[b]) > 1; d += n * x; U[b] = n; ren += n * (k == 2)
            if k == 2: r = min(rootc[b], key=lambda z: (-rootc[b][z], allroots.index(z))) if rootc[b] else None
            fin.append((i, n, k, r, x))
            if k == 1: o1 += n; o2 += n * x
            elif r: rootF[r].add(fam[i]); org[i][r] += n
        sh.append(d / t); tot += t; dup += d
        if ren / t < .1 and o1: on += o1; od += o2
    for i, n, k, r, x in fin: comp['своё' if k == 1 else 'неопознанное переименованное' if r is None else 'общие библиотеки' if len(rootF[r]) >= 3 else 'редкое'] += n
    eq(f'случайные {trial}: доля', R['B']['доля_повтора_всего'], dup / tot); eq(f'случайные {trial}: медиана', R['B']['доля_повтора_в_приложении']['медиана'], st.median(sh)); eq(f'случайные {trial}: уникальное', R['B']['уникального_всего'], sum(U.values()) / tot)
    for k in ('общие библиотеки', 'своё', 'редкое', 'неопознанное переименованное'): eq(f'случайные {trial}: {k}', R['B']['состав'][k]['всего'], comp[k] / tot)
    if on: eq(f'случайные {trial}: повтор своего', R['B']['своё_в_читаемых']['повтор_своего_всего'], od / on)
    ok_n = sum(c['okhttp3'] >= 300 for c in org); eq(f'случайные {trial}: OkHttp', R['B']['органы']['сеть (HTTP)']['по_реализациям'].get('OkHttp', 0), ok_n)
    # кривая: те же порядки, счёт множествами
    g = np.random.default_rng(20261225); num, den = collections.Counter(), collections.Counter(); mine = [{b: n for _, n, _, b in ms if n >= T} for _, ms, _ in apps]; betas = []
    for p in range(20):
        seen = set(); V, S, v, s = [], [], 0, 0
        for pos, i in enumerate(g.permutation(N)):
            new = sum(n for b, n in mine[i].items() if b not in seen); seen |= set(mine[i]); z = sum(mine[i].values()); num[pos + 1] += new; den[pos + 1] += z; v += new; s += z; V.append(v); S.append(s)
        k0 = min(19, N // 2); x, y = np.log(S[k0:]), np.log(V[k0:]); betas.append(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())
    c = R['B']['кривая_усвоения']; eq(f'случайные {trial}: 1-е', c['доля_нового']['1'], 1.0)
    for a, b, k in ((2, 2, '2'), (5, 5, '5'), (9, 11, '9–11')): eq(f'случайные {trial}: кривая {k}', c['доля_нового'][k], sum(num[j] for j in range(a, b + 1)) / sum(den[j] for j in range(a, b + 1)))
    eq(f'случайные {trial}: показатель', c['показатель_степени']['среднее'], float(np.mean(betas)))
print('всё сошлось' if not bad else f'не сошлось: {len(bad)}'); sys.exit(1 if bad else 0)
