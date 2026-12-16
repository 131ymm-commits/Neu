"""REG32-01, после р2 (находка 3 г): ложный уровень таблицы исходов как она есть — table() из kid/reg32_read.py на мирах без эффекта ветвей.
Мир: 12 ветвей × 10 сидов (90–99); у всех ветвей одно распределение (эффекта нет). Сид решён с вероятностью q; связь ветвей сида — общий
латентный сдвиг (ρ). М2 ветви на сиде — общий сдвиг сида плюс шум ветви (парные разности — без эффекта). Интервал — парный t, как kid/tstat.py.
Считаю долю миров, где сработала строка о добавке (головы 2о, 2, 3, 2н, 4 или шаг и маркер 5, 6, 7, 5н) — ложная тревога серии: эффекта у добавок
нет. Строка 1 (база решает) в таком мире не ложна — база и правда решает с долей q; строка 11 (машины) — описательная, здесь машины не связаны
(ветви сида связаны только через ρ), на деле base2 и base3 ближе к base. Монте-Карло, а не точный перебор.
python3 experiments/2026-12-16_REG32-01/table_null/table_null_mc.py [N]"""
import math, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
from tstat import tq
from statistics import NormalDist
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
T975 = tq(.975, 9); SEEDS = list(range(90, 100)); ARMS = RD.ARMS
def world(rng, q, rho):
    w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
    sol = z < (NormalDist().inv_cdf(q) if q > 0 else -np.inf)
    m2 = rng.normal(size=10)[None, :] + rng.normal(size=(12, 10))
    A = {a: {"solves": int(sol[i].sum()) >= RD.SOLVES, "seeds": SEEDS, "first090": [None] * 10, "still_growing": 0} for i, a in enumerate(ARMS)}
    ix = {a: i for i, a in enumerate(ARMS)}; P = {}
    for x, y in RD.PAIRS:
        d = m2[ix[x]] - m2[ix[y]]; m = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
        P[f"{x}−{y}"] = {"M1_only_first": int((sol[ix[x]] & ~sol[ix[y]]).sum()), "M1_only_second": int((sol[ix[y]] & ~sol[ix[x]]).sum()), "M2": [m, m - h, m + h]}
    return {"steps": 1000000, "arms": A, "pairs": P}
def exact_one(q):
    """Одна разность М1 при ρ 0, точный перебор мультиномиального счёта (n10, n01) по 10 сидам: новое правило и прежнее (≥ 3 больше)."""
    p1 = q * (1 - q); p0 = 1 - 2 * p1; new = old = 0.
    for a in range(11):
        for b in range(11 - a):
            pr = math.comb(10, a) * math.comb(10 - a, b) * p1 ** a * p1 ** b * p0 ** (10 - a - b)
            new += pr * RD.m1_helps(a, b); old += pr * (a - b >= 3)
    return new, old
print("одна разность, только М1, ρ 0 (точный перебор): q | новое правило | прежнее «≥ 3 больше»")
for q in (.05, .1, .2, .3, .4, .5): print(f"{q} | {exact_one(q)[0]:.4f} | {exact_one(q)[1]:.4f}")
rng = np.random.default_rng(20261216)
print(f"N = {N} миров на строку; эффекта ветвей нет; «тревога» — сработала строка, кроме 10п/10о")
print("q (доля решённых) | ρ | ложная добавка (головы или шаг) | строка 1 | головы (2о, 2, 3, 2н, 4) | шаг и маркер (5, 6, 7, 5н) | строка 11")
for q in (0., .1, .3, .5):
    for rho in (0., .5):
        al = r1 = hd = st = mc = 0
        for _ in range(N):
            t = RD.table(world(rng, q, rho)); rows = t["rows"]
            h_ = any(isinstance(r, tuple) for r in rows); s_ = any(r in (5, 6, 7, "5н") for r in rows)
            al += h_ or s_; r1 += rows == [1]; hd += h_; st += s_; mc += bool(t["machines"])
        print(f"{q} | {rho} | {al / N:.3f} | {r1 / N:.3f} | {hd / N:.3f} | {st / N:.3f} | {mc / N:.3f}")
