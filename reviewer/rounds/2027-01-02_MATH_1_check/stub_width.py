#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Заглушки проверки строк о средней ширине: С-01, С-02, С-05, С-09, С-10, С-11. Правда известна, архивы опытов не читаются.
Запуск: python3 -B stub_width.py > stub_width.out"""
import itertools
import math
import time

import numpy as np

T0 = time.process_time()
R2PI = math.sqrt(2 * math.pi)
g = np.random.default_rng(20270102)


def emax(cov, m=400_000, seed=1):
    """E max нормального вектора с нулевым средним и ковариацией cov — это meanWidth/√(2π)."""
    r = np.random.default_rng(seed)
    w, v = np.linalg.eigh(np.asarray(cov, float))
    z = r.normal(size=(m // 2, len(w))) * np.sqrt(np.clip(w, 0, None))
    x = z @ v.T
    return 0.5 * (x.max(1).mean() + (-x).max(1).mean())


def over(q, n, m=300_000, seed=2):
    """Независимые кандидаты с правдой q, n меток: средняя (заявка − правда) лучшего по меткам."""
    r = np.random.default_rng(seed)
    q = np.asarray(q, float)
    s = r.binomial(n, q, size=(m, len(q))) / n
    j = (s + 1e-9 * r.random(s.shape)).argmax(1)
    return float((s[np.arange(m), j] - q[j]).mean())


print('== С-01: прирост потолка и прирост самого самообмана')
n = 25
for name, q2, qn in (('новый равен прежним', [0.5, 0.5], 0.5), ('новый заметно лучше', [0.5, 0.5], 0.9), ('новый заметно хуже', [0.5, 0.5], 0.1)):
    a, b = over(q2, n), over(q2 + [qn], n)
    c2 = np.diag([x * (1 - x) / n for x in q2])
    c3 = np.diag([x * (1 - x) / n for x in q2 + [qn]])
    w2, w3 = emax(c2), emax(c3)
    print(f'  {name}: самообман {a:.4f} → {b:.4f} (прирост {b - a:+.4f}); ширина/√2π {w2:.4f} → {w3:.4f} (прирост {w3 - w2:+.4f}); '
          f'по строке вышло бы {a + w3 - w2:.4f}')

print('== С-02: лучшая из двух; граница √(δ/(2πn)), δ = 0,3, n = 478')
delta, n, m = 0.3, 478, 200_000


def pair_over(pa, pb, n_eff, m=m, seed=3):
    """Разность «верно/неверно»: +1 с вер. pa, −1 с вер. pb. Завышение лучшей = E(заявка − правда) по паре; общая часть вклада не даёт."""
    r = np.random.default_rng(seed)
    x = r.multinomial(n_eff, [pa, pb, 1 - pa - pb], size=m)
    d = (x[:, 0] - x[:, 1]) / n_eff
    mu = pa - pb
    # ошибка выбранного относительно середины пары: ±(d − mu)/2
    e = np.where(d > 0, d - mu, np.where(d < 0, -(d - mu), 0.0)) / 2
    return float(e.mean())


b = math.sqrt(delta / (2 * math.pi * n))
print(f'  граница {b:.5f}; n по формуле для ε = 0,01: {delta / (2 * math.pi * 1e-4):.1f}; без знания δ (δ = 1): {1 / (2 * math.pi * 1e-4):.1f}')
print(f'  равное качество: {pair_over(0.15, 0.15, n):.5f}; разное (0,20 и 0,10): {pair_over(0.20, 0.10, n):.5f}')
print(f'  478 задач пучками по 10 одинаковых (48 независимых): {pair_over(0.15, 0.15, 48):.5f} — выше границы {b:.5f}')
print('  четыре ветви: замкнутая формула через попарные расстояния Σ ℓ·(π − двугранный угол)/2π против счёта')


def width4(P):
    """Средняя ширина тетраэдра (отрезок = длина) по вершинам P (4×3): Σ по рёбрам ℓ·(π − θ)/(2π)."""
    s = 0.0
    for i, j in itertools.combinations(range(4), 2):
        k, l = [t for t in range(4) if t not in (i, j)]
        e = P[j] - P[i]
        L = np.linalg.norm(e)
        e = e / L
        u = P[k] - P[i] - ((P[k] - P[i]) @ e) * e
        v = P[l] - P[i] - ((P[l] - P[i]) @ e) * e
        th = math.acos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))
        s += L * (math.pi - th) / (2 * math.pi)
    return s


for t in range(3):
    P = g.normal(size=(4, 3)) * (1, 1, 0.5)
    print(f'    тетраэдр {t}: формула {width4(P) / R2PI:.4f}, счёт {emax(P @ P.T, 1_000_000, 10 + t):.4f}, полусумма рёбер/3 для сравнения '
          f'{sum(np.linalg.norm(P[i] - P[j]) for i, j in itertools.combinations(range(4), 2)) / 3 / R2PI:.4f}')
E4 = np.eye(4)
Q = np.linalg.svd(E4 - E4.mean(0))[0][:, :3] * np.linalg.svd(E4 - E4.mean(0))[1][:3]
print(f'    четыре независимых: формула {width4(Q):.4f}/√2π = {width4(Q) / R2PI:.4f}; табличное E max четырёх N(0,1) = 1,0294')

print('== С-05: девять кандидатов с общей трудностью, ответы — буквы; W по ответам и меткам, потолок, граница без меток')
H, n, m = 9, 200, 4000


def world(mu, r, n):
    """Ответ кандидата: верный (0) или один из 5 неверных (1…5, частый — 1). Общая трудность задачи."""
    d = r.normal(size=n)
    u = mu[:, None] + 0.7 * d[None, :] + math.sqrt(1 - 0.49) * r.normal(size=(H, n))
    wr = np.where(r.random((H, n)) < 0.6, 1, r.integers(2, 6, (H, n)))
    return np.where(u > 0, 0, wr)


Z = np.random.default_rng(77).normal(size=(4000, H))
Z = np.vstack([Z, -Z])


def w_from_dist2(D2, n):
    """E max по матрице квадратов расстояний: центрированный Грам."""
    J = np.eye(H) - 1.0 / H
    w, v = np.linalg.eigh(-0.5 * J @ D2 @ J)
    return float(((Z * np.sqrt(np.clip(w, 0, None))) @ v.T).max(1).mean() / math.sqrt(n))


for name, mu in (('равные', np.zeros(H)), ('разные (0,3…0,7)', np.linspace(-0.52, 0.52, H)), ('один заметно лучше', np.r_[np.full(H - 1, -0.3), 0.9])):
    r = np.random.default_rng(5)
    q = np.array([0.5 * (1 + math.erf(x / math.sqrt(2))) for x in mu])
    o, W, Wb = [], [], []
    for i in range(1500):
        a = world(mu, r, n)
        c = (a == 0).astype(float)
        s = c.mean(1)
        j = int((s + 1e-9 * r.random(H)).argmax())
        o.append(s[j] - q[j])
        if i < 150:
            C = np.cov(c)
            dg = np.diag(C)
            W.append(w_from_dist2(dg[:, None] + dg[None, :] - 2 * C, n))
            Wb.append(w_from_dist2((a[:, None, :] != a[None, :, :]).mean(2), n))
    print(f'  {name}: завышение {np.mean(o):+.4f}; W {np.mean(W):.4f}; граница без меток {np.mean(Wb):.4f}; заявка по правилу «доля − W» минус правда '
          f'{np.mean(o) - np.mean(W):+.4f}')

print('== С-09: порядок двух наборов по настоящему завышению и по трём мерам (шум кандидата σ = 1)')


def real(mu, cov, m=400_000):
    r = np.random.default_rng(9)
    e = r.multivariate_normal(np.zeros(len(mu)), cov, size=m, method='cholesky')
    j = (np.asarray(mu) + e).argmax(1)
    return float(e[np.arange(m), j].mean())


def neff(cov):
    """Число по собственным значениям матрицы корреляций (Σλ)²/Σλ²."""
    d = np.sqrt(np.diag(cov))
    w = np.linalg.eigvalsh(cov / d[:, None] / d[None, :])
    return float(w.sum() ** 2 / (w ** 2).sum())


A = (np.zeros(8), 0.8 * np.ones((8, 8)) + 0.2 * np.eye(8))
B = (np.array([6.0, 0, 0]), np.eye(3))
for nm, (mu, cov) in (('А: 8 похожих (корр. 0,8), качество равное', A), ('Б: 3 независимых, один лучше на 6σ', B)):
    print(f'  {nm}: настоящее завышение {real(mu, cov):.3f}; W {emax(cov):.3f}; число кандидатов {len(mu)}; по собственным значениям {neff(cov):.2f}')

print('== С-10: смеси голов и нелинейные правила; Брайер смеси')
r = np.random.default_rng(11)
n = 300
d = r.normal(size=n)
cor = (0.5 * d[None, :] + 0.87 * r.normal(size=(9, n)) + np.linspace(-0.2, 0.2, 9)[:, None] > 0).astype(float)
X = cor - cor.mean(1, keepdims=True)
wts = r.dirichlet(np.ones(9) * 0.5, 400)
mix = wts @ X
maj = (cor.sum(0) >= 5).astype(float)


def W_of(V):
    Zu = np.random.default_rng(13).normal(size=(6000, n))
    Zu = np.vstack([Zu, -Zu])
    return float((Zu @ V.T).max(1).mean() / n)


print(f'  W девяти голов {W_of(X):.5f}; плюс 400 смесей {W_of(np.vstack([X, mix])):.5f}; плюс голосование {W_of(np.vstack([X, maj - maj.mean()])):.5f}')
conf = np.clip(0.55 + 0.25 * cor + 0.1 * r.normal(size=cor.shape), 0.01, 0.99)
br = (conf - cor) ** 2
w = wts[0]
pick = r.choice(9, size=(20000, n), p=w)
emp = br[pick, np.arange(n)[None, :]].mean()
print(f'  Брайер случайной головы с весами: счёт розыгрышем {emp:.5f}, средний с весами {w @ br.mean(1):.5f} (линеен); '
      f'Брайер усреднённой уверенности при тех же весах {((w @ conf - w @ cor) ** 2).mean():.5f} (другая величина)')
print(f'  лучшая из 400 смесей по доле верных {(wts @ cor.mean(1)).max():.4f} ≤ лучшая голова {cor.mean(1).max():.4f}: перебор весов головы не обгоняет')

print('== С-11: план 2^(8−2), ничто не действует, шум клетки σ = 1')
ab = np.array(list(itertools.product((0, 1), repeat=6)))
pl = np.column_stack([ab, ab[:, [0, 1, 2, 3]].sum(1) % 2, ab[:, [0, 1, 4, 5]].sum(1) % 2])
S = 2 * pl - 1
m = 200_000
Y = np.random.default_rng(17).normal(size=(m, 64))
eff = Y @ S / 32                                     # действие = среднее включённых − среднее выключенных
claim = np.abs(eff).sum(1) / 2                       # прогноз модели для лучшего сочетания против среднего плана
sd = eff.std(0).mean()
print(f'  цена лучшей из 64 клеток {Y.max(1).mean():.3f}; цена по модели {claim.mean():.3f}; Σ отрезков/√2π = {8 * sd / R2PI:.3f}; '
      f'Σ отрезков без деления = {8 * sd:.3f} (в {R2PI:.2f} раза больше цены)')
g11 = 0.5
Yd = Y[:60_000].copy()
Yd[:, 0] += 1.0                                       # одна клетка и вправду лучше на 1σ
best = Yd.argmax(1)
gain = Yd.max(1)
in_price = gain <= 2.38 + 2 * 0.45
print(f'  клетка 0 вправду лучше на 1σ: она победила в {np.mean(best == 0):.3f} прогонов, из них выигрыш «в пределах цены» (≤ 2,38σ) — '
      f'{np.mean(gain[best == 0] <= 2.38):.3f}: малый выигрыш не доказывает, что победитель не лучше')
print('время процессора, с:', round(time.process_time() - T0, 1))
