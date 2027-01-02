"""REG32-01 р2, проверяющий: патч к проверкам kid/reg32_read.py после правок р1 — мир настоящей формы на 12 ветвей.
python3 test_reg32_read_r2.py [<корень с kid/>]     (< 1 с)
Мир: 12 ветвей × 10 сидов (90–99), кривые из 20 точек по 50 000 шагов, неравные числа по сидам (не арифметическая прогрессия:
медиана ≠ среднему), зерно мер 3250 (как на тесте), λ 0,3 и 1,0, у части сидов длина 7 доходит до 0,9 на кривой, а итог ниже.
Ожидания — независимый пересчёт (среднее — sum/len, первая точка — по целым k из 1000) и литералы README §3.
Убивает мои живые мутанты р2: Q09, Q22, Q23, Q29, Q33, Q34, Q35."""
import os, sys
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
ok = []
def chk(name, cond): ok.append((name, bool(cond)))

ARMS = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1")  # README §3
HEADS = {"reg": "a", "regshuf": "a", "regb": "ab", "reg1": "a", "regshuf1": "a", "regb1": "ab"}
LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13); SEEDS = range(90, 100)
rng = np.random.default_rng(23); R = {}; K7 = {}
def fr(k): return float(np.mean(np.arange(1000) < k))   # доля k из 1000, как reg32.acc
for arm in ARMS:
    for s in SEEDS:
        top = int(rng.integers(300, 990)); ks = [min(999, max(0, int(top * (i + 1) / 20 + rng.integers(-40, 40)))) for i in range(20)]
        if s % 3 == 0: ks[11] = 930                        # кривая дошла до 0,9 на шаге 600 000 …
        if s % 3 == 0 and s % 2 == 0: ks[-1] = 850         # … а итог ниже 0,9 (не решён)
        if s == 91: ks[3] = 899                            # граница: 0,899 — ещё не 0,9 (точная доля k/1000)
        K7[(arm, s)] = ks
        c = [{"step": 50000 * (i + 1), "acc5": fr(min(999, k + 50)), "acc7": fr(k), "acc10": fr(k // 2)} for i, k in enumerate(ks)]
        f = {f"acc{L}": fr(int(rng.integers(200, 990))) for L in LENS}; f["acc7"] = c[-1]["acc7"]
        r = {"arm": arm, "seed": s, "steps": 1000000, "lam": (1.0 if arm.endswith("1") else .3) if arm in HEADS else 0., "mseed": 3250,
             "final": f, "guess": {f"guess{L}": g for L, g in zip(LENS, (.905, .5, .3, .2, .15, .13, .118, .115, .112))}, "curve": c,
             "probe": {**{f"a{q}": {"acc": round(float(rng.uniform(.1, 1)), 4), "major": .11} for q in range(7)}, "bmod7": {"acc": round(float(rng.uniform(.14, .6)), 4), "major": .15}},
             "probe_prev": {**{f"a{q}": {"acc": round(float(rng.uniform(.1, 1)) ** 2, 4), "major": .11} for q in range(7)}, "bmod7": {"acc": round(float(rng.uniform(.14, .6)) ** 3, 4), "major": .15}},
             "conf": {f"conf{L}": float(rng.uniform(.3, 1)) for L in LENS}, "self": {f"self{L}": float(rng.normal(0, .3)) ** 3 for L in LENS},
             "data_hash": 1000 + s, "init_hash": 7. * s, "seconds": float(rng.uniform(4000, 6000))}
        if arm in HEADS: r["heads"] = {**{f"a{q}": round(float(rng.uniform(.2, 1)), 3) for q in range(7)}, **({"bmod7": round(float(rng.uniform(.1, .9)), 3)} if "b" in HEADS[arm] else {})}
        R[(arm, s)] = r
S = RD.summary(R)
def mean(xs): xs = list(xs); return sum(xs) / len(xs)
HALF = 5e-5 + 1e-9  # сводка округляет до 4 знаков; среднее 10 чисел с 4 знаками ровно на половине округляется по шуму порядка сложения

chk("1 сводка пишет зерно мер жизней (3250 на тесте), а не зерно пилота", S["mseed"] == 3250)
chk("2 λ голов в сводке — оба значения: [0,3; 1,0]", S["lam"] == [.3, 1.0])
chk("3 самообман по ветви — среднее по сидам на длинах 4, 7, 10 (пересчёт sum/len)",
    all(abs(S["arms"][a]["self_mean"][L] - mean(R[(a, s)]["self"][f"self{L}"] for s in SEEDS)) <= HALF for a in ARMS for L in (4, 7, 10)))
chk("4 пробник h_{T−1} по ветви — среднее acc по сидам, все ключи (пересчёт sum/len)",
    all(set(S["arms"][a]["probe_prev_mean"]) == {f"a{q}" for q in range(7)} | {"bmod7"}
        and all(abs(S["arms"][a]["probe_prev_mean"][k] - mean(R[(a, s)]["probe_prev"][k]["acc"] for s in SEEDS)) <= HALF for k in S["arms"][a]["probe_prev_mean"]) for a in ARMS))
def first(ks): return next((50000 * (i + 1) for i, k in enumerate(ks) if k >= 900), None)
chk("5 скорость: по одной записи на каждый сид ветви, в порядке сидов; первая точка с длиной 7 ≥ 0,9 — и у сидов с итогом ниже 0,9",
    all(S["arms"][a]["first090"] == [first(K7[(a, s)]) for s in SEEDS] for a in ARMS)
    and any(x is not None and not (R[(a, s)]["final"]["acc7"] >= .9) for a in ARMS for s, x in zip(SEEDS, S["arms"][a]["first090"])))
T = RD.show(S).splitlines()
def block(a):  # строки ветви: от её заголовка до следующего заголовка ветви
    i = next(j for j, l in enumerate(T) if l.startswith(f"{a}: n ")); j = next((q for q in range(i + 1, len(T)) if not T[q].startswith("   ")), len(T)); return T[i:j]
pp_ok = sf_ok = True
for a in ARMS:
    b = block(a); lp = [l for l in b if "пробник h_T−1" in l]; ls = [l for l in b if "самообман" in l]
    pp_ok &= len(lp) == 1 and all(f"{k} {v}" in lp[0] for k, v in S["arms"][a]["probe_prev_mean"].items())
    sf_ok &= len(ls) == 1 and all(f"{v}" in ls[0] for v in S["arms"][a]["self_mean"].values()) and len(ls[0].split(":")[-1].split()) == 3
chk("6 текст: строка «пробник h_T−1» печатает средние probe_prev своей ветви", pp_ok)
chk("7 текст: строка самообмана печатает три числа — длины 4, 7, 10", sf_ok)

for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
