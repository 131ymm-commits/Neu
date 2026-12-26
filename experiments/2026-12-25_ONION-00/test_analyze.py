#!/usr/bin/env python3
"""ONION-00: проверка разбора на данных с известным ответом. Вызов: test_analyze.py [путь к analyze.py]
1) пример, посчитанный руками; 2) случайные данные против второго, наивного счёта (словари и множества, без numpy).
Код выхода 1 при любом расхождении."""
import collections, importlib.util, json, os, random, statistics as st, struct, sys, tempfile, zlib
import numpy as np
P = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'analyze.py')
sp = importlib.util.spec_from_file_location('an', P); an = importlib.util.module_from_spec(sp); sys.dont_write_bytecode = True; sp.loader.exec_module(an)
ORG = {'_': 'x', 'сеть (HTTP)': {'OkHttp': ['okhttp3'], 'Ktor': ['io.ktor'], 'Volley': ['com.android.volley']}}
bad = []
def eq(name, got, want, tol=1e-4):
    ok = got == want if isinstance(want, (str, int, dict, list, tuple)) or want is None else abs(got - want) <= tol
    if not ok: bad.append(name); print(f'НЕ СОШЛОСЬ {name}: получено {got}, ждали {want}')

def nm(m):
    """отпечаток имени: пятый элемент, если задан, иначе класс и b"""
    return m[4] if len(m) > 4 else zlib.crc32(f'{m[0]}{m[3]}'.encode())

def build(wd, apps):
    """apps: [(id, [(класс, n, a, b[, имя])], [[имя.so, размер, crc]])]"""
    os.makedirs(os.path.join(wd, 'h'), exist_ok=True); rows = []
    for i, (aid, ms, so) in enumerate(apps):
        cl = sorted({m[0] for m in ms}); ix = {c: k for k, c in enumerate(cl)}
        open(os.path.join(wd, 'h', f'{i}.cls'), 'w').write(''.join(c + '\n' for c in cl))
        open(os.path.join(wd, 'h', f'{i}.bin'), 'wb').write(b''.join(struct.pack('<IIQQQ', ix[m[0]], m[1], m[2], m[3], nm(m)) for m in ms))
        rows.append(dict(id=aid, n=i, ok=True, r8=i % 2 == 0, license='MIT', native=so, dex_bytes=1000, apk_bytes=5000, res_bytes=1, assets_bytes=2, other_bytes=3, dex_parsed=[dict(classes=len(cl), methods=len(ms), units=sum(m[1] for m in ms))]))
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
eq('состав читаемых', {k: v['всего'] for k, v in R['B']['состав_читаемых'].items()}, {'общие библиотеки': round(300 / 500, 4), 'своё': round(20 / 500, 4), 'редкое': round(180 / 500, 4), 'неопознанное переименованное': 0.0})

# по имени. Читаемых три (четвёртое переименовано). Объём 200+200+200. Функция 1 есть у всех (100, 120, 100; тела 1, 3, 1), функция 2 — у двух (50, 50; тело одно)
# повтор: 150 + 170 + 100 = 420. Одинаковое тело у пары: функция 1 — 1 из 3 пар, функция 2 — 1 из 1; вес — средний размер 320/3 и 50
NAM = [('com.a1.x', [('Lokhttp3/A;', 100, 11, 1, 1), ('Lokhttp3/B;', 50, 12, 2, 2), ('Lcom/a1/x/O;', 50, 13, 9)], []), ('com.b1.x', [('Lokhttp3/A;', 120, 14, 3, 1), ('Lokhttp3/B;', 50, 12, 2, 2), ('Lcom/b1/x/O;', 30, 15, 10)], []),
       ('com.c1.x', [('Lokhttp3/A;', 100, 11, 1, 1), ('Lcom/c1/x/O;', 100, 16, 11)], []), ('com.d1.x', [('La/a;', 100, 17, 1, 77)], [])]
with tempfile.TemporaryDirectory() as wd: build(wd, NAM); R = an.run(wd, ORG, None, 200, 2)
M = R['по_имени']; eq('имя: приложений', M['приложений'], 3); eq('имя: единиц', M['единиц'], 600); eq('имя: повтор', M['доля_повтора_всего'], 420 / 600)
eq('имя: доли', [M['доля_повтора_в_приложении'][k] for k in ('мин', 'медиана', 'макс')], [0.5, 0.75, 0.85])
D = M['разные_тела']; eq('тела: функций', D['функций'], 2); eq('тела: медиана', D['тел_на_функцию']['медиана'], 1.5); eq('тела: одинаковые', D['два_приложения_одно_тело'], (320 / 3 * (1 / 3) + 50) / (320 / 3 + 50))
eq('тела: порог семейств', an.run.__defaults__[-1], 10)
# ступени на том же примере: точных копий 150 + 50 + 100 = 300 из 600; только по имени — 120 (функция 1 у второго приложения); своё 180
W = R['ступени']; eq('ступени', {k: v['всего'] for k, v in W['ступени_в_читаемых'].items()}, {'точная копия есть у других': 0.5, 'та же функция у других, тело другое': 0.2, 'общая библиотека, повтора нет': 0.0, 'своё, повтора нет': 0.3, 'прочее': 0.0})
eq('ступени: приложения', [W['ступени_в_читаемых']['точная копия есть у других']['в_приложении'][k] for k in ('мин', 'медиана', 'макс')], [0.25, 0.5, 0.75])
eq('своё в единицах', [W['своё_в_единицах']['единиц'][k] for k in ('мин', 'медиана', 'макс')] + [W['своё_в_единицах']['методов']['макс']], [30.0, 50.0, 100.0, 1.0])
eq('сборки', {k: (v['приложений'], v['единиц']['медиана'], v['повтор_B']['макс'], v['переименовано']['макс'], v['своё']['макс']) for k, v in W['по_сборке'].items()}, {'R8': (2, 200.0, 0.75, 0.0, 0.5), 'без R8': (2, 150.0, 1.0, 1.0, 0.15), 'R8, читаемые': (2, 200.0, 0.75, 0.0, 0.5)})
eq('строки', [(x['id'], x['единиц'], x['своё'], x['повтор_B'], x['повтор_M'], x['читаемое'], x['r8']) for x in R['_по_приложениям']], [('com.a1.x', 200, 50, 150, 150, True, True), ('com.b1.x', 200, 30, 50, 170, True, False), ('com.c1.x', 200, 100, 100, 100, True, True), ('com.d1.x', 100, 0, 100, None, False, False)])

# свой код в пакете с чужим именем (org.other у com.a1.x) остаётся «редким», даже если две переименованные программы несут одну его короткую функцию;
# до третьего прогона приписанные по отпечатку программы шли в счёт семейств, и весь пакет становился «общей библиотекой»
FOR = [('com.a1.x', [('Lorg/other/Big;', 1000, 1, 10, 1), ('Lorg/other/Tiny;', 20, 2, 20, 2)], []), ('com.b1.x', [('La/a;', 20, 3, 20, 3), ('Lb/b;', 100, 4, 30, 4)], []), ('com.c1.x', [('La/c;', 20, 5, 20, 5), ('Lb/d;', 200, 6, 40, 6)], []),
       ('com.d1.x', [('Lokhttp3/A;', 60, 7, 50, 7), ('Lcom/d1/x/O;', 40, 8, 60, 8)], []), ('com.e1.x', [('Lokhttp3/A;', 60, 7, 50, 7)], []), ('com.f1.x', [('Lokhttp3/B;', 50, 9, 70, 9), ('Lokhttp3/A;', 50, 7, 51, 7)], [])]
with tempfile.TemporaryDirectory() as wd: build(wd, FOR); R = an.run(wd, ORG, None, 5, 2)
eq('чужое имя: состав', {k: v['всего'] for k, v in R['B']['состав'].items()}, {'общие библиотеки': round(220 / 1620, 4), 'своё': round(40 / 1620, 4), 'редкое': round(1060 / 1620, 4), 'неопознанное переименованное': round(300 / 1620, 4)})
eq('чужое имя: корни', {x['корень']: (x['приложений'], x['семейств']) for x in R['B']['крупнейшие_корни']}, {'org.other': (3, 1), 'okhttp3': (3, 3)})
# не найдено по имени: a1 — 1020 редкого из 1020; d1 — 40 своего из 100; e1 — 0; f1 — 50 библиотечного из 100. R8 — чётные номера (a1, e1)
Z = R['ступени']['нет_по_имени']; eq('нет по имени: все', (Z['все']['приложений'], Z['все']['всего']), (4, round(1110 / 1280, 4))); eq('нет по имени: сборки', {k: (Z[k]['приложений'], Z[k]['доля']['мин'], Z[k]['доля']['макс'], Z[k]['всего']) for k in ('R8', 'без R8')}, {'R8': (2, 0.0, 1.0, round(1020 / 1080, 4)), 'без R8': (2, 0.4, 0.5, round(90 / 200, 4))})
eq('нет по имени: виды', {k: (Z['все'][k]['медиана'], Z['все'][k]['макс']) for k in ('общие_библиотеки', 'своё', 'редкое', 'неопознанное')}, {'общие_библиотеки': (0.0, 0.5), 'своё': (0.0, 0.4), 'редкое': (0.0, 1.0), 'неопознанное': (0.0, 0.0)})
eq('нет по имени: своё и редкое', (Z['без R8']['своё_и_редкое']['макс'], Z['R8']['своё_и_редкое']['макс'], Z['все']['единиц']['макс']), (0.4, 1.0, 1020.0))
eq('нет по имени: строки', [x['нет_по_имени'] for x in R['_по_приложениям']][3:], [dict(общие_библиотеки=0, своё=40, редкое=0, неопознанное=0), dict(общие_библиотеки=0, своё=0, редкое=0, неопознанное=0), dict(общие_библиотеки=50, своё=0, редкое=0, неопознанное=0)])

# две программы одного семейства с одной функцией (тела разные) повтором не считаются
FAM = [('com.a1.x', [('Lokhttp3/A;', 100, 1, 1, 1)], []), ('com.a1.y', [('Lokhttp3/A;', 100, 2, 2, 1)], []), ('com.b1.z', [('Lcom/b1/z/O;', 100, 3, 5)], [])]
with tempfile.TemporaryDirectory() as wd: build(wd, FAM); R = an.run(wd, ORG, None, 5, 2)
eq('ступени: одно семейство', {k: v['всего'] for k, v in R['ступени']['ступени_в_читаемых'].items()}, {'точная копия есть у других': 0.0, 'та же функция у других, тело другое': 0.0, 'общая библиотека, повтора нет': 0.0, 'своё, повтора нет': 0.3333, 'прочее': 0.6667})

# второй способ на случайных данных
rng = random.Random(7); CL = ['Lokhttp3/A;', 'Lio/ktor/B;', 'Landroidx/room/C;', 'Lkotlin/D;', 'La/b/E;', 'Lq/F;', 'Lorg/rare/G;', None]
for trial in range(3):
    apps = []
    for i in range(14):
        aid = f"{rng.choice(['com', 'org'])}.f{rng.randrange(9)}.app{i}"; own = 'L' + '/'.join(an.family(aid).split('.')) + '/M;'
        ms = []
        for _ in range(120):
            b = rng.randrange(260); n = 5 + (b * 7919) % 90; c = CL[b % 8] if rng.random() < .8 else rng.choice(CL)
            if c == 'Lorg/rare/G;' and i > 2: c = 'La/b/H;'   # читаемое имя org.rare — только у первых трёх программ, у прочих тот же код переименован
            ms.append((c or own, n, b * 10 + rng.randrange(2), b, zlib.crc32(f'{c or own}{b % 97}'.encode())))
        apps.append((aid, ms, []))
    with tempfile.TemporaryDirectory() as wd: build(wd, apps); R = an.run(wd, ORG, None, 20, 3)
    N = len(apps); T = 16; fam = [an.family(a[0]) for a in apps]; whoF, whoA = collections.defaultdict(set), collections.defaultdict(set); rootc = collections.defaultdict(collections.Counter)
    for i, (aid, ms, _) in enumerate(apps):
        for c, n, a, b, _ in ms:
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
        for c, n, a, b, _ in ms:
            if n < T: continue
            r, k = an.place(c, fam[i]); t += n; x = len(whoF[b]) > 1; d += n * x; U[b] = n; ren += n * (k == 2)
            if k == 2: r = min(rootc[b], key=lambda z: (-rootc[b][z], allroots.index(z))) if rootc[b] else None
            fin.append((i, n, k, r, x))
            if k == 1: o1 += n; o2 += n * x
            elif r:
                org[i][r] += n
                if k == 0: rootF[r].add(fam[i])
        sh.append(d / t); tot += t; dup += d
        if ren / t < .1 and o1: on += o1; od += o2
    for i, n, k, r, x in fin: comp['своё' if k == 1 else 'неопознанное переименованное' if r is None else 'общие библиотеки' if len(rootF[r]) >= 3 else 'редкое'] += n
    eq(f'случайные {trial}: доля', R['B']['доля_повтора_всего'], dup / tot); eq(f'случайные {trial}: медиана', R['B']['доля_повтора_в_приложении']['медиана'], st.median(sh)); eq(f'случайные {trial}: уникальное', R['B']['уникального_всего'], sum(U.values()) / tot)
    for k in ('общие библиотеки', 'своё', 'редкое', 'неопознанное переименованное'): eq(f'случайные {trial}: {k}', R['B']['состав'][k]['всего'], comp[k] / tot)
    if on: eq(f'случайные {trial}: повтор своего', R['B']['своё_в_читаемых']['повтор_своего_всего'], od / on)
    ok_n = sum(c['okhttp3'] >= 300 for c in org); eq(f'случайные {trial}: OkHttp', R['B']['органы']['сеть (HTTP)']['по_реализациям'].get('OkHttp', 0), ok_n)
    # кривая: те же порядки, счёт множествами
    g = np.random.default_rng(20261225); num, den = collections.Counter(), collections.Counter(); mine = [{b: n for _, n, _, b, _ in ms if n >= T} for _, ms, _ in apps]; betas = []
    for p in range(20):
        seen = set(); V, S, v, s = [], [], 0, 0
        for pos, i in enumerate(g.permutation(N)):
            new = sum(n for b, n in mine[i].items() if b not in seen); seen |= set(mine[i]); z = sum(mine[i].values()); num[pos + 1] += new; den[pos + 1] += z; num['R8' if i % 2 == 0 else 'D8', pos + 1] += new; den['R8' if i % 2 == 0 else 'D8', pos + 1] += z; v += new; s += z; V.append(v); S.append(s)
        k0 = min(19, N // 2); x, y = np.log(S[k0:]), np.log(V[k0:]); betas.append(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())
    c = R['B']['кривая_усвоения']; eq(f'случайные {trial}: 1-е', c['доля_нового']['1'], 1.0)
    for a, b, k in ((2, 2, '2'), (5, 5, '5'), (9, 11, '9–11')): eq(f'случайные {trial}: кривая {k}', c['доля_нового'][k], sum(num[j] for j in range(a, b + 1)) / sum(den[j] for j in range(a, b + 1)))
    for gr, nm_ in (('R8', 'доля_нового_R8'), ('D8', 'доля_нового_без_R8')):
        for a, b, k in ((2, 2, '2'), (5, 5, '5'), (9, 11, '9–11')): eq(f'случайные {trial}: кривая {gr} {k}', c[nm_][k], sum(num[gr, j] for j in range(a, b + 1)) / sum(den[gr, j] for j in range(a, b + 1)))
    eq(f'случайные {trial}: показатель', c['показатель_степени']['среднее'], float(np.mean(betas)))
    # по имени, вторым способом: только читаемые, первое тело приложения под этим именем
    cl = [i for i, (_, ms, _) in enumerate(apps) if sum(m[1] for m in ms if m[1] >= T and an.place(m[0], fam[i])[1] == 2) / sum(m[1] for m in ms if m[1] >= T) < .1]; M = R['по_имени']
    if len(cl) > 1:
        F1 = collections.defaultdict(set); tt = dd = 0; first = []
        for i in cl:
            d = {}
            for m in apps[i][1]:
                if m[1] >= T: F1[m[4]].add(fam[i]); d.setdefault(m[4], (m[1], m[3]))
            first.append(d)
        for i in cl:
            for m in apps[i][1]:
                if m[1] >= T: tt += m[1]; dd += m[1] * (len(F1[m[4]]) > 1)
        eq(f'случайные {trial}: имя, приложений', M['приложений'], len(cl)); eq(f'случайные {trial}: имя, повтор', M['доля_повтора_всего'], dd / tt)
        num = den = 0; g = np.random.default_rng(20261225)
        for p in range(20):
            seen = set(); ordr = g.permutation(len(cl))
            for pos, j in enumerate(ordr):
                if pos == 1: num += sum(n for k, (n, _) in first[j].items() if k not in seen); den += sum(n for n, _ in first[j].values())
                seen |= set(first[j])
        eq(f'случайные {trial}: имя, кривая 2', M['кривая_усвоения']['доля_нового']['2'], num / den)
        lon = collections.defaultdict(collections.Counter)   # не найдено по имени: чей код
        for i in cl:
            for c_, n, _, b, k in apps[i][1]:
                if n < T: continue
                r_, kd = an.place(c_, fam[i]); lb = (r_ if kd == 0 else (min(rootc[b], key=lambda y: (-rootc[b][y], allroots.index(y))) if rootc[b] else None)) if kd != 1 else None
                lon[i]['всего'] += n
                if len(F1[k]) < 2: lon[i]['нет'] += n; lon[i]['своё' if kd == 1 else 'неопознанное' if not lb else 'общие_библиотеки' if len(rootF[lb]) >= 3 else 'редкое'] += n
        Y = R['ступени']['нет_по_имени']['все']; eq(f'случайные {trial}: нет по имени', Y['доля']['медиана'], st.median(v['нет'] / v['всего'] for v in lon.values()))
        for k in ('общие_библиотеки', 'своё', 'редкое', 'неопознанное'): eq(f'случайные {trial}: нет по имени, {k}', Y[k]['медиана'], st.median(v[k] / v['всего'] for v in lon.values()))
        z = collections.Counter(); ownu = []
        for i in cl:
            ou = 0
            for c, n, _, b, k in apps[i][1]:
                if n < T: continue
                r_, kd = an.place(c, fam[i]); libr = kd != 1 and (r_ if kd == 0 else (min(rootc[b], key=lambda y: (-rootc[b][y], allroots.index(y))) if rootc[b] else None)); ou += n * (kd == 1)
                z['точная копия есть у других' if len(whoF[b]) > 1 else 'та же функция у других, тело другое' if len(F1[k]) > 1 else 'своё, повтора нет' if kd == 1 else 'общая библиотека, повтора нет' if libr and len(rootF[libr]) >= 3 else 'прочее'] += n
            ownu.append(ou)
        W = R['ступени']; eq(f'случайные {trial}: своё в единицах', W['своё_в_единицах']['единиц']['медиана'], float(st.median(ownu)))
        for k, v in W['ступени_в_читаемых'].items(): eq(f'случайные {trial}: ступень {k}', v['всего'], z[k] / tt)
        a = b_ = 0; nd = []
        for k, fs in F1.items():
            if len(fs) >= 3:
                v = [d[k] for d in first if k in d]; cc = collections.Counter(x[1] for x in v); w = sum(x[0] for x in v) / len(v); a += w * sum(z * (z - 1) for z in cc.values()) / (len(v) * (len(v) - 1)); b_ += w; nd.append(len(cc))
        eq(f'случайные {trial}: тел', M['разные_тела']['тел_на_функцию']['медиана'], st.median(nd)); eq(f'случайные {trial}: одно тело', M['разные_тела']['два_приложения_одно_тело'], a / b_)
print('всё сошлось' if not bad else f'не сошлось: {len(bad)}'); sys.exit(1 if bad else 0)
