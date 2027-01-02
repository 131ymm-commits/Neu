#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Заглушки проверки строк о группах: С-06, С-07, С-08, С-12, С-13, С-14. Правда известна, архивы опытов не читаются.
Запуск: python3 -B stub_groups.py > stub_groups.out"""
import itertools
import math
import time

import numpy as np

T0 = time.process_time()

print('== С-06: ложный уровень при верной нулевой (метки 20/20, статистика — разность средних), порог 0,05')
n, M = 40, 20_000
r = np.random.default_rng(1)
y = r.normal(size=(M, n))
lab = np.r_[np.ones(20), -np.ones(20)] / 20
base = np.array([r.permutation(n) for _ in range(200)])
L0 = np.array([lab[r.permutation(n)] for _ in range(1)])[0]                    # метки случайны, но одни на все повторы


def stat(L):
    return y @ L.T


t = stat(L0[None, :])[:, 0]
cyc = np.array([np.roll(L0, s) for s in range(n)])                             # подгруппа: n сдвигов
p_cyc = (stat(cyc) >= t[:, None] - 1e-12).mean(1)
rnd = np.array([L0[p] for p in base])                                          # 200 случайных перестановок
bb = (stat(rnd) >= t[:, None] - 1e-12).sum(1)
p_raw, p_plus = bb / 200, (bb + 1) / 201
print(f'  сдвиги по кругу ({n}): P(p ≤ 0,05) = {(p_cyc <= 0.05).mean():.4f}; 200 случайных без поправки {(p_raw <= 0.05).mean():.4f}; '
      f'с (b+1)/(B+1) {(p_plus <= 0.05).mean():.4f}')
print(f'  порог 0,0025: сдвиги {(p_cyc <= 0.0025).mean():.4f} (наименьшее p {1 / n}), 200 случайных без поправки {(p_raw <= 0.0025).mean():.4f}, с поправкой '
      f'{(p_plus <= 0.0025).mean():.4f} (наименьшее p {1 / 201:.4f}); восемь блоков, 2^8 знаков: наименьшее p {1 / 256:.4f} > 0,0025 — не отвергнет никогда')
ps = [p_cyc]
for q in range(9):                                                             # та же подгруппа в девяти других нумерациях задач
    pm = r.permutation(n)
    inv = np.argsort(pm)
    C = np.array([np.roll(L0[pm], s)[inv] for s in range(n)])
    ps.append((stat(C) >= t[:, None] - 1e-12).mean(1))
print(f'  лучшая из десяти подгрупп, выбранная после данных: P(p ≤ 0,05) = {(np.min(ps, 0) <= 0.05).mean():.4f} — подгруппу надо назвать до данных')

print('== С-07: заявка = min(прежняя, C′)')
r = np.random.default_rng(2)
worse_same, err0, err1 = 0, [], []
M, n, acc = 20_000, 50, 0.7
off = np.where(r.random((M, n)) < acc, 0, r.integers(1, 1000, (M, n)))
Cp = np.array([np.unique(o, return_counts=True)[1].max() for o in off]) / n
a = (off == 0).mean(1)
for cl in (0.5, 0.7, 0.9):
    new = np.minimum(cl, Cp)
    worse_same += int((np.abs(new - a) > np.abs(cl - a) + 1e-12).sum())
    print(f'  прежняя заявка {cl}: |заявка − точность в среде 0,7| было {abs(cl - acc):.3f}, стало {np.abs(new - acc).mean():.3f}')
print(f'  против точности на тех же задачах стало хуже в {worse_same} случаях из {3 * M}; C′ < точности: {(Cp < a - 1e-12).sum()}')
o2 = np.where(r.random(2000) < 0.3, 0, -100)
print(f'  голова с постоянным «минус сто» в 70 % задач: точность {(o2 == 0).mean():.2f}, C′ {max((o2 == 0).mean(), (o2 == -100).mean()):.2f}')

print('== С-08: точное F₀ против случайных перестановок; неподвижные задачи (7 голов, 2 страты)')
r = np.random.default_rng(3)
nT, H = 400, 7
strata = r.integers(0, 2, nT)
D = np.where(r.random((nT, H)) < 0.45, 0, np.where(r.random((nT, H)) < 0.5, r.choice([-100, -10, 10, 100], (nT, H)), r.integers(-999, 999, (nT, H))))


def fm(D):
    mult = (D[:, :, None] == D[:, None, :]).sum(2)
    c = (D == 0).sum(1)
    w = np.where(D != 0, mult, 0).max(1)
    return (w >= 1) & (w >= c)


def perm(D, r):
    out = D.copy()
    for k in range(H):
        for s in (0, 1):
            w = np.nonzero((strata == s) & (D[:, k] != 0))[0]
            out[w, k] = D[w[r.permutation(len(w))], k]
    return out


marg = {}
for k in range(H):
    for s in (0, 1):
        v, c = np.unique(D[(strata == s) & (D[:, k] != 0), k], return_counts=True)
        marg[k, s] = dict(zip(v.tolist(), (c / c.sum()).tolist()))


def p_major(ws, c, s):
    """P(какой-то неверный ответ набрал ≥ c голосов) при независимых ответах голов ws: включения и исключения по значениям не нужны —
    прямой перебор разбиений голов на «одинаковые» группы через суммы степеней."""
    if len(ws) == 0:
        return 0.0
    if c <= 1:
        return 1.0
    if len(ws) < c:
        return 0.0
    vals = sorted(set().union(*[marg[k, s].keys() for k in ws]))
    P = np.array([[marg[k, s].get(v, 0.0) for v in vals] for k in ws])           # головы × значения
    # производящая функция по подмножествам голов: f[mask] — вероятность, что головы mask разложены по уже пройденным значениям, каждое < c голосов
    m = len(ws)
    f = np.zeros(1 << m)
    f[0] = 1.0
    subs = [(sub, [i for i in range(m) if sub >> i & 1]) for sub in range(1, 1 << m) if bin(sub).count('1') < c]
    for j in range(len(vals)):
        nf = f.copy()
        for sub, idx in subs:
            pr = np.prod(P[idx, j])
            if pr > 0:
                free = [q for q in range(1 << m) if q & sub == 0]
                nf[[q | sub for q in free]] += pr * f[free]
        f = nf
    return 1.0 - f[-1]


F = fm(D).mean()
cc, ww = (D == 0).sum(1), (D != 0).sum(1)
inv_row = (cc <= 1) | (ww < cc)
ex = np.array([p_major([k for k in range(H) if D[i, k] != 0], int(cc[i]), int(strata[i])) for i in range(nT)])
K = 1500
mc = np.array([fm(perm(D, r)) for _ in range(K)], float)
print(f'  F = {F:.4f}; F₀ точно {ex.mean():.5f}; по {K} перестановкам {mc.mean():.5f} ± {mc.mean(1).std() / math.sqrt(K):.5f}; '
      f'шум среднего по 10 перестановкам {mc.mean(1).std() / math.sqrt(10):.4f}')
print(f'  задачи «верных ≤ 1 или неверных < верных»: {inv_row.mean():.3f}; исход от перестановки менялся у них в {(mc[:, inv_row].std(0) > 0).sum()} из {inv_row.sum()}, '
      f'у остальных — в {(mc[:, ~inv_row].std(0) > 0).sum()} из {(~inv_row).sum()}')

print('== С-12: число орбит поворотов против |X|/|G|')


def orbits(n, k):
    seen, c = set(), 0
    for x in itertools.product(range(k), repeat=n):
        if x not in seen:
            c += 1
            for s in range(n):
                seen.add(x[s:] + x[:s])
    return c


for n_, k_ in ((3, 2), (4, 2), (6, 2), (12, 2), (6, 3)):
    X = k_ ** n_
    burn = sum(k_ ** math.gcd(s, n_) for s in range(n_)) // n_
    print(f'  {n_} бусин, {k_} цвета: |X|/|G| = {X / n_:.2f} (вверх {math.ceil(X / n_)}), орбит перебором {orbits(n_, k_)}, по Бернсайду {burn}')

print('== С-13: усреднение по сдвигам со сдвигом ответа обратно')
r = np.random.default_rng(5)


def head(a, b, kind):
    """Голова: «перенос» — теряет сотню переноса всегда; «шум» — верна в 60 %, иначе ошибается на случайное число."""
    if kind == 'постоянная −100':
        return a + b - 100
    if kind == 'теряет перенос':
        return a + b - 10 * ((a % 10 + b % 10) >= 10)
    e = np.where(r.random(a.shape) < 0.6, 0, r.integers(-50, 51, a.shape))
    return a + b + e


a, b = r.integers(100, 400, 2000), r.integers(10, 100, 2000)
S = np.arange(0, 200)
for kind in ('постоянная −100', 'теряет перенос', 'шум'):
    avg = np.mean([head(a + s, b, kind) - s for s in S], 0)
    print(f'  {kind}: точность до {(head(a, b, kind) == a + b).mean():.3f}; после усреднения по {len(S)} сдвигам ровно верных {(np.round(avg) == a + b).mean():.3f}, '
          f'средняя ошибка {np.mean(avg - a - b):+.2f}')

print('== С-14: c² и отношение сдвигов')
r = np.random.default_rng(6)
n = 2000
w = r.multinomial(n, np.full(n, 1 / n), size=4000)
print(f'  c² бутстрепа {w.var(0).mean():.4f} (1 − 1/n = {1 - 1 / n:.4f}); половина {2 * 0.5 / 0.5 - 1:.2f}; четверть {4 - 1:.2f}; три четверти {4 / 3 - 1:.3f}')


def shifts(x, fun, B, r):
    """Сдвиг статистики (среднее повторов минус точка): бутстреп, половины и четверти без возвращения."""
    n = len(x)
    t = fun(x)
    bo = np.mean([fun(x[r.integers(0, n, n)]) for _ in range(B)]) - t
    ha = np.mean([fun(x[r.permutation(n)[:n // 2]]) for _ in range(B)]) - t
    qu = np.mean([fun(x[r.permutation(n)[:n // 4]]) for _ in range(B)]) - t
    return bo, ha, qu


def entropy(x):
    c = np.unique(x, return_counts=True)[1] / len(x)
    return float(-(c * np.log(c)).sum())


def nn1(x):
    """Доля задач, чей ближайший сосед (кроме самой строки) с той же меткой; метки случайны, сигнала нет."""
    o = np.argsort(x[:, 0], kind='stable')
    v, l = x[o, 0], x[o, 1]
    dl, dr = np.r_[np.inf, np.diff(v)], np.r_[np.diff(v), np.inf]
    nb = np.where(dl <= dr, np.r_[l[:1], l[:-1]], np.r_[l[1:], l[-1:]])
    return float((nb == l).mean())


N = 400
x = r.normal(size=N)
res = {'квадрат среднего': (x + 0.3, lambda v: float(v.mean() ** 2), 20000)}
mu9 = np.linspace(-0.04, 0.04, 9)
X9 = (r.random((N, 9)) < 0.5 + mu9).astype(float)
res['наибольшая из девяти средних'] = (X9, lambda v: float(v.mean(0).max()), 8000)
res['энтропия частот (много редких значений)'] = (r.zipf(1.6, N) % 100000, entropy, 3000)
res['ближайший сосед, метки случайны'] = (np.column_stack([r.random(N), r.integers(0, 2, N)]), nn1, 3000)
for nm, (d, f, B) in res.items():
    bo, ha, qu = shifts(d, f, B, r)
    print(f'  {nm}: сдвиг бутстрепа {bo:+.5f}, половин {ha:+.5f} (отношение {bo / ha:.2f}), четвертей {qu:+.5f} (четверть/половина {qu / ha:.2f})')
print('время процессора, с:', round(time.process_time() - T0, 1))
