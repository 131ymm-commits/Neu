"""LADDER-01, раунд 2: выбор n по разбросу 10 сидов пилота — какая мощность правила пересечения выходит на самом деле.
Шесть независимых проверок D (три FT, три удержания), у каждой истинная величина эффекта d = μ/σ одинакова и такова,
что истинное n для мощности всего правила 0,8 близко к 35. Пилот: 10 сидов → оценка σ по каждой проверке; n — первое в [20, 60]
с мощностью ≥ 0,8 по оценке (как choose_n, но мощность — нормальным приближением одностороннего t на уровне 0,025).
Печать: доля пилотов, после которых истинная мощность при выбранном n ниже 0,8, и её квантили; то же при σ, раздутом до
верхней 80-процентной границы (дисперсия × 9/χ²₀,₂(9) = 9/5,380)."""
import math
import numpy as np
from statistics import NormalDist
Z = NormalDist(); ZC = Z.inv_cdf(.975)
def pw(d, n, k=6): return Z.cdf(d * math.sqrt(n) - ZC) ** k   # все k проверок
def choose(ds):
    for n in range(20, 61):
        if np.prod([Z.cdf(d * math.sqrt(n) - ZC) for d in ds]) >= .8: return n
    return 60
d_true = next(d for d in np.linspace(.2, 1.5, 2601) if pw(d, 35) >= .8)
rg = np.random.default_rng(1); real, real_inf, ns, ns_inf = [], [], [], []
for _ in range(4000):
    s_hat = np.sqrt(rg.chisquare(9, 6) / 9)          # σ̂/σ по 10 сидам
    n = choose(d_true / s_hat); n2 = choose(d_true / (s_hat * math.sqrt(9 / 5.380)))
    real.append(pw(d_true, n)); real_inf.append(pw(d_true, n2)); ns.append(n); ns_inf.append(n2)
real, real_inf = np.array(real), np.array(real_inf)
print(f"истинное d = {d_true:.3f}: истинное n для 0,8 — 35 (мощность {pw(d_true, 35):.3f})")
print(f"n по σ пилота: медиана n {np.median(ns):.0f}; доля пилотов с истинной мощностью < 0,8 — {np.mean(real < .8):.2f}; "
      f"квантили мощности 10/50/90 % — {np.quantile(real, .1):.2f} / {np.median(real):.2f} / {np.quantile(real, .9):.2f}")
print(f"n по верхней 80-% границе σ: медиана n {np.median(ns_inf):.0f}; доля < 0,8 — {np.mean(real_inf < .8):.2f}; "
      f"квантили 10/50/90 % — {np.quantile(real_inf, .1):.2f} / {np.median(real_inf):.2f} / {np.quantile(real_inf, .9):.2f}")
