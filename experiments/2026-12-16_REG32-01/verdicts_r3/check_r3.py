"""Моя вторая проверка находок 1, 2, 5, 7 р3 (свой мир и свой перебор; не код проверяющего)."""
import sys, math, copy, json
import numpy as np
from statistics import NormalDist
sys.path.insert(0, '/home/user/Neu/kid')
import reg32_read as RD
from tstat import tq
T = tq(.975, 9); SEEDS = list(range(90, 100)); ND = NormalDist()
def thr(q): return -np.inf if q <= 0 else (np.inf if q >= 1 else ND.inv_cdf(q))
def world(rng, q, qx=None, x="reg", rho=0., delta=.6, sig=.05, f090=False):
    w = rng.normal(size=10); qs = {a: q for a in RD.ARMS}
    if qx is not None: qs[x] = qx
    sol = {a: (math.sqrt(rho) * w + math.sqrt(1 - rho) * rng.normal(size=10)) < thr(qs[a]) for a in RD.ARMS}
    sh = rng.normal(size=10) * (0 if delta else 1)
    m2 = {a: delta * sol[a] + sh + sig * rng.normal(size=10) for a in RD.ARMS}
    gap = 1000000 // 20
    A = {a: {"solves": int(sol[a].sum()) >= RD.SOLVES, "seeds": SEEDS, "still_growing": 0,
             "first090": [int(rng.integers(6, 20)) * gap if (f090 and s) else None for s in sol[a]]} for a in RD.ARMS}
    P = {}
    for a, b in RD.PAIRS:
        d = m2[a] - m2[b]; m = float(d.mean()); h = T * float(d.std(ddof=1)) / math.sqrt(10)
        P[f"{a}−{b}"] = {"M1_only_first": int((sol[a] & ~sol[b]).sum()), "M1_only_second": int((sol[b] & ~sol[a]).sum()), "M2": [m, m - h, m + h]}
    return {"steps": 1000000, "arms": A, "pairs": P}
def nogate(S):
    S2 = copy.deepcopy(S)
    for b in ("base", "base2", "base3"): S2["arms"][b]["solves"] = False
    return RD.table(S2)
ADD = lambda rows: any(isinstance(r, tuple) or r in (5, 6, 7, "5н") for r in rows)
out = {}
rng = np.random.default_rng(777)
N = 2000
print("(1а) сильная добавка reg: q0 → q1; столбцы: строка 1 | A в заданиях (сейчас) | A в заданиях без ворот строки 1")
for rho in (0., .5):
    for q0, q1 in ((.3, .8), (.4, .9), (.3, .6)):
        r1 = c = cn = 0
        for _ in range(N):
            S = world(rng, q0, q1, rho=rho); t = RD.table(S); r1 += t["rows"] == [1]; c += "A" in t["jobs"]; cn += "A" in nogate(S)["jobs"]
        print(f"  ρ {rho}, {q0} → {q1}: {r1/N:.3f} | {c/N:.3f} | {cn/N:.3f}"); out[f"1a_{rho}_{q0}_{q1}"] = [r1/N, c/N, cn/N]
print("(1б) без эффекта; столбцы: строка 1 | ложная добавка | ложная добавка при «строка 1 не сработала» | ложная добавка без ворот (все миры)")
for model, kw in (("М2 связана", dict(delta=.6, sig=.05)), ("модель автора", dict(delta=0, sig=1.))):
    for rho in (0., .5):
        for q in (.3, .4, .5):
            r1 = fa = fa_c = n_c = fa_ng = 0
            for _ in range(N):
                S = world(rng, q, rho=rho, **kw); t = RD.table(S); g = t["rows"] == [1]; r1 += g; a_ = ADD(t["rows"]); fa += a_
                if not g: n_c += 1; fa_c += a_
                fa_ng += ADD(nogate(S)["rows"])
            print(f"  {model}, ρ {rho}, q {q}: {r1/N:.3f} | {fa/N:.3f} | {fa_c/max(n_c,1):.3f} (n {n_c}) | {fa_ng/N:.3f}"); out[f"1b_{model}_{rho}_{q}"] = [r1/N, fa/N, fa_c/max(n_c,1), fa_ng/N]
# (2) точный перебор одной разности М1, ρ 0: моя запись правил по README (не RD.m1_helps)
def sp(k, n): return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
def new_rule(a, b): return (b == 0 and a >= 3) or (a + b > 0 and sp(a, a + b) <= .025)
def old_rule(a, b): return a - b >= 3
def power(q0, q1, rule):
    p10 = q1 * (1 - q0); p01 = q0 * (1 - q1); p00 = 1 - p10 - p01; s = 0.
    for a in range(11):
        for b in range(11 - a):
            s += math.comb(10, a) * math.comb(10 - a, b) * p10 ** a * p01 ** b * p00 ** (10 - a - b) * rule(a, b)
    return s
print("(2) мощность М1 одной разности, ρ 0, точный перебор: q0 → q1 | новое | прежнее")
for q0, q1 in ((0, .3), (.1, .4), (.2, .5), (.3, .6), (.4, .7), (.3, .8), (.4, .9)):
    a, b = power(q0, q1, new_rule), power(q0, q1, old_rule); print(f"  {q0} → {q1}: {a:.3f} | {b:.3f}"); out[f"2_{q0}_{q1}"] = [a, b]
# (7) уровень нового правила, ρ 0, однородные сиды, сетка 0,001
best = max((power(q, q, new_rule), q) for q in np.arange(.001, .999, .001))
print(f"(7) наибольший уровень нового правила (однородные, ρ 0): {best[0]:.5f} при q {best[1]:.3f}"); out["7_max"] = best
# неоднородные: k сидов с p_disc 1/2 (q 1/2), прочие согласны всегда
for k in (5, 6, 7, 8):
    L = sum(math.comb(k, n) / 2 ** k * sum(math.comb(n, a) / 2 ** n * new_rule(a, n - a) for a in range(n + 1)) for n in range(k + 1))
    print(f"    k {k} сидов на грани: {L:.4f}"); out[f"7_k{k}"] = L
# (5) «ускоряет» без эффекта: first090 равномерно 6..19 у решённых, независимо
print("(5) без эффекта скорости: доля миров с непустым «ускоряют» (по всем 9 парам OPP), М2 связана")
for rho in (0., .5):
    for q in (.3, .5):
        f = 0
        for _ in range(N):
            S = world(rng, q, rho=rho, f090=True); f += bool([x for x, y in RD.OPP.items() if RD.faster(S, x, y)])
        print(f"  ρ {rho}, q {q}: {f/N:.3f}"); out[f"5_{rho}_{q}"] = f / N
json.dump(out, open('/tmp/claude-0/s/165575337334/scratchpad/reg32r3v/check_r3.json', 'w'), ensure_ascii=False, indent=1, default=float)
