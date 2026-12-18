"""Проверяющий, LADDER-01 р4, находка 1: p_upper (kid/ladder_read.py) при большом t. На коде 4c3386ce ПАДАЕТ — это проверка исправления
fix_p_upper_r4.diff, а не самопроверка текущего кода. python3 test_r4_p_upper.py <папка kid>; код выхода 1 при провале.
Причина: tstat._cdf интегрирует плотность Симпсоном на [0, t] по 4001 точке; при t в тысячи шаг больше ширины пика плотности,
и 1 − _cdf(t) уходит вверх (0,01 при t ≈ 4500, 0,025 при t ≈ 5400, до 0,08–0,105 при t ≈ 9700), потом ниже нуля. У постоянного
контраста из непредставимых чисел (0,2; 0,1) разброс не ровно 0, а ~1e-17: t ~ 1e16, и p = ±3·10¹¹."""
import math, os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"))
import numpy as np
import ladder_read as R

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
def t_sf(x, nu):  # P(T > x), целое nu: А — С 26.7.3 и 26.7.4 (как в test_r4_patch.py)
    th = math.atan(abs(x) / math.sqrt(nu)); c, s = math.cos(th), math.sin(th)
    if nu % 2:
        tot = 0.
        if nu > 1:
            tot = term = c
            for k in range(3, nu - 1, 2): term *= (k - 1) / k * c * c; tot += term
        A_ = 2 / math.pi * (th + s * tot)
    else:
        tot = term = 1.
        for k in range(2, nu - 1, 2): term *= (k - 1) / k * c * c; tot += term
        A_ = s * tot
    p = (1 - A_) / 2; return p if x >= 0 else 1 - p
def vec_t(tv, n):  # вектор длины n: ст. откл. 1, среднее tv/√n — t ровно tv
    z = np.random.default_rng(n).normal(0, 1, n); z = (z - z.mean()) / z.std(ddof=1); return tv / math.sqrt(n) + z
bad = []
for n in (10, 20, 60):
    prev = 1.
    for tv in (3., 10., 100., 1e3, 3e3, 4.5e3, 5.5e3, 7e3, 9.7e3, 1.2e4, 1.5e4, 3e4, 1e5, 1e7):
        p = R.p_upper(vec_t(tv, n), n)
        if not (0. <= p <= prev + 1e-12 and p <= max(1e-9, 10 * t_sf(tv, n - 1))): bad.append(f"n {n}, t {tv:g}: p {p:.3g}")
        prev = p
check("1. p односторонний не растёт с t и не выходит из [0, 1] при t до 1e7 (n = 10, 20, 60); при t ≥ 3000 — меньше 1e-9", not bad, "; ".join(bad[:4]))
pv = [R.p_upper([.2] * 3, 3), R.p_upper([-.2] * 3, 3), R.p_upper([.1] * 60, 60)]
check("2. постоянный контраст из непредставимых чисел (разброс ~1e-17): p ≈ 0 при среднем > 0, ≈ 1 при < 0", 0 <= pv[0] <= 1e-9 and 1 - 1e-9 <= pv[1] <= 1 and 0 <= pv[2] <= 1e-9, str(pv))
dif = max(abs(R.p_upper(vec_t(tv, n), n) - t_sf(tv, n - 1)) for n in (3, 10, 60) for tv in (-5., -1., 0., .5, 2., 2.5, 4., 20.))
check("3. при обычных t (−5…20) — как t-хвост конечными рядами (до 1e-9)", dif < 1e-9, f"{dif:.1e}")
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if OK else 1)
