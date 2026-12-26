#!/usr/bin/env python3
"""ONION-00B: review_checks.py на выдуманных программах. Формула вероятности сверяется с полным перебором всех семёрок через код замера (analyze.Shared). Код выхода 1 - не сошлось."""
import itertools, math, sys
import numpy as np, analyze as Z, review_checks as V, marked
bad = 0
def eq(a, b, what, tol=1e-9):
    global bad; ok = abs(a - b) <= tol if isinstance(a, float) else a == b; bad += not ok; print('да ' if ok else 'НЕ ', what, '' if ok else f': вышло {a}, ждали {b}')
def prog(i, C=(), bumps=(), syms=(), first=(), hits=(), sym0=(), S=1000, kind='android', sets=('A',), lang='jvm', live=True, **k):
    C = [(list(c) + [j])[:8] for j, c in enumerate(C)]; g = sum(c[1] for c in C); return dict(dict(id=f'p{i}', n=i, url=f'https://github.com/o{i}/p{i}', kind=kind, наборы=list(sets), назначения=list(sets), живая=live, t_head=Z.LIVE_FROM, t_base=Z.ALIVE0, roots=[f'r{i}'], L0=dict(own=S), L1=dict(own=S), Ly=[S] * 4, langs={lang: S},
        commits=C, syms=list(syms), first=list(first), hits=[list(h) for h in hits], bumps=[list(b) for b in bumps], sym0=list(sym0), строк_git=g, строк_ветви=g, строк_итога=g), **k)
c = lambda a, step=None, day=10, ai=0: [day, a, a, 0, 0, 0, ai] + ([] if step is None else [step])
up = lambda j, k='x', a=1, b=2: [j, k, [a, 0, 0], [b, 0, 0]]

# вероятность: таблица против перебора
T = V.chances(9); eq([round(x, 12) for x in T], [round(1 - math.comb(9 - m, 7) / math.comb(9, 7), 12) for m in range(10)], 'вероятность по формуле'); eq(V.chances(7).tolist(), [0.] + [1.] * 7, 'семь соседей: любая общая правка общая наверняка')

# все меры: точная формула против перебора всех 36 семёрок из девяти соседей старым кодом
class All:                                                      # вместо случайных чисел - по строке на каждую семёрку: у своих ноль, у остальных единица
    def random(s, shape): M = np.ones(shape); [M.__setitem__((k, list(t)), 0) for k, t in enumerate(itertools.combinations(range(shape[1]), 7))]; return M
r = np.random.default_rng(3); names = [f'a.N{k}' for k in range(12)]; libs = ['x', 'y', 'z']; R = []
for i in range(10):
    n = int(r.integers(3, 7)); C = [c(int(r.integers(0, 90)), int(r.integers(0, 4))) for _ in range(n)]; loc = sorted(r.choice(12, 5, False).tolist())
    R.append(prog(i, C, bumps=[up(int(r.integers(n)), libs[int(r.integers(3))], *sorted(r.choice(5, 2, False).tolist())) for _ in range(3)], syms=[names[k] for k in loc], first=[int(r.integers(n)) for _ in loc], sym0=[names[int(k)] for k in r.choice(12, 2, False) if int(k) not in loc],
                  hits=[[int(r.integers(-1, n)), sorted(r.choice(5, int(r.integers(1, 3)), False).tolist()), int(r.integers(1, 9))] for _ in range(8)]))
Z.DRAWS, old = math.comb(9, 7), Z.DRAWS; a, b = Z.Shared(R), V.Exact(R); worst, some = 0, 0
for i in range(10):
    pool = [j for j in range(10) if j != i]; x, y = a.lines(i, pool, All()), b.lines(i, pool); worst = max(worst, max(abs(x[k] - y[k]) for k in x)); some += sum(0 < x[k] < x['все'] for k in Z.KINDS); assert set(y) == set(x) | {V.STEPS}
Z.DRAWS = old; eq(worst < 1e-9 and some > 30, True, f'восемь мер у десяти программ: формула равна перебору (наибольшая разница {worst:.1e}, нетривиальных чисел {some})')

# широко по шагам: подъём версии в одной правке, чужое имя в другой, третья - в том же слиянии, четвёртая сама по себе
one = prog(0, [c(100, 5), c(50, 5), c(30, 7), c(20, 9)], bumps=[up(0)], syms=['a.N'], first=[2], hits=[[2, [0], 3]]); E = V.Exact([one, prog(1, [c(1)], bumps=[up(0)]), prog(2, [c(1)], syms=['a.N'], first=[0], hits=[[0, [0], 1]])] + [prog(k, [c(1)]) for k in range(3, 8)]); y = E.lines(0, list(range(1, 8)))
eq([y[k] for k in ('версии', 'версии по шагам', 'правки_с_именем', 'широко', V.STEPS)], [100., 150., 30., 130., 180.], 'широко по шагам: слияние целиком и правка с именем')

# пометки: целиком и частью
M = [dict(что='правка', род='android', программа='p0', правка=0, строк_в_файле=7), dict(что='правка', род='android', программа='p0', правка=0, строк_в_файле=5), dict(что='правка', род='android', программа='p0', правка=1, строк_в_файле=5), dict(что='файл', род='android', программа='p0', строк=300)]; R = [prog(0, [c(100), c(50), c(30)])]
f = lambda marks: [[x[1] for x in marked.strip(R, marks)[0][0]['commits']], marked.strip(R, marks)[0][0]['L0']['own']]
eq([f(M), f(V.whole(M)), f(V.whole(M, ('p0', 1)))], [[[88, 45, 30], 700], [[0, 0, 30], 700], [[88, 0, 30], 700]], 'пометки: один файл, правки целиком, целиком одна'); eq([m['строк_в_файле'] for m in M[:3]], [7, 5, 5], 'исходные пометки целы')

# доли: медиана по назначениям и все вместе расходятся, как посчитано руками
def world():
    R = []
    for i in range(16):                                         # назначение A: восемь мелких, половина добавленного общая; B: восемь крупных, общего нет; у обоих размер 1000
        A = i < 8; k = 100 if A else 900; R.append(prog(i, [c(k), c(k, day=800, ai=int(i % 2))], bumps=[[1, 'depA' if A else f'dep{i}', [1, 0, 0], [2, 0, 0]]], sets=('A' if A else 'B',)))
    return R
s = V.shares('android', world())['меры']['версии']; eq([s['доля_по_назначениям'][0], s['доля_все_вместе'][0], s['размеров_все_вместе'][0], s['размеров_по_назначениям'][0]], [.25, 800 / 16000, 800 / 16000, .05], 'доли: медиана 1/4, все вместе 1/20'); eq('широко по шагам' in Z.KINDS, False, 'список мер замера не тронут')
t, z = V.top('android', world()), Z.study('android', world(), np.random.default_rng(Z.SEED))[0]; eq([t['верх'][v] for v in Z.VARIANTS], [z['верх'][v] for v in Z.VARIANTS], 'верхнее число всеми способами равно счёту замера'); eq((t['живых'], t['наборов'], t['правило']), (16, 2, z['правило']), 'состав и ответ правила те же')

# длина правок и пометка ИИ
q = V.lengths('android', [prog(0, [c(10), c(11), c(100), c(101), c(1000), c(1001), c(0)]), prog(1, [c(5)], S=10)]); eq([q['правок'], q['строк'], *[round(x * 6) for x in q['доля_правок']], *[round(x * 2223) for x in q['доля_строк']]], [6, 2223, 1, 2, 2, 1, 10, 111, 1101, 1001], 'длина правок: границы и мелкая программа вне счёта')
q = V.machine('android', world()); eq([q['доля_строк_с_пометкой'], q['доля_последнего_года']], [.25, .5], 'пометка ИИ и последний год'); print('сошлось' if not bad else 'НЕ СОШЛОСЬ'); sys.exit(bool(bad))
