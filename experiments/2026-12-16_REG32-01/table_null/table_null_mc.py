"""REG32-01, после р3 (находки 1, 2, 5, 7): ложный уровень и мощность таблицы исходов как она есть — table() из kid/reg32_read.py.
До р3 этот файл считал таблицу р2 (вывод — table_null_mc.txt и table_null_mc_more3.txt; они остаются как были).
Мир: 12 ветвей × 10 сидов (90–99); сид решён с вероятностью q (у добавки reg в мирах «сильной добавки» — q1); связь ветвей сида — общий
латентный сдвиг (ρ). М2 ветви на сиде — две модели: «автора» (общий сдвиг сида плюс шум, не связана с решённостью) и «связанная»
(0,6 у решённого сида плюс шум 0,05, как у проверяющего р3). first090 у решённых сидов — равномерно 6…19 точек кривой, независимо
(эффекта скорости нет). Интервал — парный t, как kid/tstat.py. Монте-Карло, а не точный перебор; разделы 1–2 — точный перебор.
python3 experiments/2026-12-16_REG32-01/table_null/table_null_mc.py [N]"""
import math, os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
from tstat import tq
from statistics import NormalDist
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
T975 = tq(.975, 9); SEEDS = list(range(90, 100)); ARMS = RD.ARMS; ND = NormalDist(); GAP = 1000000 // 20
def thr(q): return -np.inf if q <= 0 else np.inf if q >= 1 else ND.inv_cdf(q)
def world(rng, q, rho, linked, qx=None):
    w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
    qs = np.array([qx if (qx is not None and a == "reg") else q for a in ARMS]); sol = z < np.array([thr(v) for v in qs])[:, None]
    m2 = (.6 * sol + .05 * rng.normal(size=(12, 10))) if linked else (rng.normal(size=10)[None, :] + rng.normal(size=(12, 10)))
    f090 = rng.integers(6, 20, size=(12, 10)) * GAP
    A = {a: {"solves": int(sol[i].sum()) >= RD.SOLVES, "M1_solved": int(sol[i].sum()), "n": 10, "seeds": SEEDS, "still_growing": 0,
             "first090": [int(f090[i, j]) if sol[i, j] else None for j in range(10)]} for i, a in enumerate(ARMS)}
    ix = {a: i for i, a in enumerate(ARMS)}; P = {}
    for x, y in RD.PAIRS:
        d = m2[ix[x]] - m2[ix[y]]; m = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
        P[f"{x}−{y}"] = {"M1_only_first": int((sol[ix[x]] & ~sol[ix[y]]).sum()), "M1_only_second": int((sol[ix[y]] & ~sol[ix[x]]).sum()), "M2": [m, m - h, m + h]}
    return {"steps": 1000000, "arms": A, "pairs": P}
def tri(q0, q1, rule):
    """Одна разность М1, ρ 0, точный перебор мультиномиального счёта (n10, n01) по 10 сидам: P(rule) при доле решённых X q1 и Y q0."""
    p10, p01 = q1 * (1 - q0), q0 * (1 - q1); p00 = 1 - p10 - p01; s = 0.
    for a in range(11):
        for b in range(11 - a):
            s += math.comb(10, a) * math.comb(10 - a, b) * p10 ** a * p01 ** b * p00 ** (10 - a - b) * rule(a, b)
    return s
print("1. Уровень одной разности М1 без эффекта, ρ 0, однородные сиды (точный перебор): q | «сильный» (m1_helps) | «кандидат» (m1_cand)")
for q in (.05, .1, .2, .3, .4, .5): print(f"   {q} | {tri(q, q, RD.m1_helps):.4f} | {tri(q, q, RD.m1_cand):.4f}")
mx = max((tri(q, q, RD.m1_helps), q) for q in np.arange(.001, .5005, .001)); mc = max((tri(q, q, RD.m1_cand), q) for q in np.arange(.001, .5005, .001))
print(f"   наибольшее по q (сетка 0,001 до 0,5; p1 = q(1 − q) симметрично): «сильный» {mx[0]:.5f} при q {mx[1]:.3f}; «кандидат» {mc[0]:.5f} при q {mc[1]:.3f}")
for k in (5, 6, 7, 8):
    L = lambda rule: sum(math.comb(k, n) / 2 ** k * sum(math.comb(n, a) / 2 ** n * rule(a, n - a) for a in range(n + 1)) for n in range(k + 1))
    print(f"   неоднородные: {k} сидов «на грани» (решён с вероятностью 1/2 у каждой ветви), прочие — обеими или никем: «сильный» {L(RD.m1_helps):.4f}, «кандидат» {L(RD.m1_cand):.4f}")
print("2. Мощность М1 одной разности, ρ 0 (точный перебор): q опоры → q добавки | «сильный» | «кандидат»")
for q0, q1 in ((0, .3), (0, .5), (.1, .4), (.2, .5), (.3, .6), (.4, .7), (.3, .8), (.4, .9)): print(f"   {q0} → {q1}: {tri(q0, q1, RD.m1_helps):.3f} | {tri(q0, q1, RD.m1_cand):.3f}")
ADD = lambda rows: any(isinstance(r, tuple) or r in (5, 6, 7, "5н") for r in rows)
rng = np.random.default_rng(20261216)
print(f"3. Без эффекта ветвей, N = {N} миров на строку. «Ложная добавка» — сработала строка о добавке (2о, 2, 3н, 3, 2н, 4, 5, 6, 7, 5н).")
print("   модель М2 | ρ | q | строка 1 (пул ≥ 15 из 30) | ложная добавка: кандидат | сильный | кандидат при М1 base 0 / 1–2 / 3–4 / ≥ 5 (доля миров) | «ускоряют» непусто | строка 11")
for linked in (False, True):
    for rho in (0., .5):
        for q in (0., .1, .3, .4, .5):
            r1 = fc = fs = fa = mc_ = 0; bins = {k: [0, 0] for k in ("0", "1–2", "3–4", "≥ 5")}
            for _ in range(N):
                S = world(rng, q, rho, linked); t = RD.table(S); a_ = ADD(t["rows"]); r1 += t["row1"]; fc += a_; fs += ADD(t["strong"]["rows"])
                fa += bool(t["faster"]); mc_ += bool(t["machines"]); b = S["arms"]["base"]["M1_solved"]
                k = "0" if b == 0 else "1–2" if b <= 2 else "3–4" if b <= 4 else "≥ 5"; bins[k][0] += a_; bins[k][1] += 1
            bs = " / ".join(f"{v[0] / v[1]:.3f} ({v[1] / N:.2f})" if v[1] else "— (0)" for v in bins.values())
            print(f"   {'связанная' if linked else 'автора'} | {rho} | {q} | {r1 / N:.3f} | {fc / N:.3f} | {fs / N:.3f} | {bs} | {fa / N:.3f} | {mc_ / N:.3f}")
print(f"4. Сильная добавка reg (λ 0,3): решает с долей q1, прочие ветви и опоры — q0; М2 связанная. N = {N}.")
print("   ρ | q0 → q1 | строка 1 | задание A в тесте | строка голов λ 0,3 у «кандидата» | у «сильного»")
for rho in (0., .5):
    for q0, q1 in ((0, .3), (.2, .6), (.3, .6), (.3, .8), (.4, .7), (.4, .9)):
        r1 = ja = hc = hs = 0
        for _ in range(N):
            t = RD.table(world(rng, q0, rho, True, q1)); r1 += t["row1"]; ja += "A" in t["jobs"]
            hc += any(isinstance(r, tuple) and r[1] == .3 and r[0] != 4 for r in t["rows"]); hs += any(isinstance(r, tuple) and r[1] == .3 and r[0] != 4 for r in t["strong"]["rows"])
        print(f"   {rho} | {q0} → {q1} | {r1 / N:.3f} | {ja / N:.3f} | {hc / N:.3f} | {hs / N:.3f}")
print("5. Мощность одного парного t (10 сидов, df 9), односторонние 2,5 % против поправки Бонферрони на 9 вопросов (2,5 % / 9); Монте-Карло, 200 000 повторов")
tb = tq(1 - .025 / 9, 9); print(f"   пороги t: {T975:.3f} и {tb:.3f}")
for d in (.5, .8, 1., 1.2, 1.5):
    x = rng.normal(d, 1, size=(200000, 10)); t = x.mean(1) / (x.std(1, ddof=1) / math.sqrt(10))
    print(f"   d {d}: {float((t > T975).mean()):.3f} → {float((t > tb).mean()):.3f}")
