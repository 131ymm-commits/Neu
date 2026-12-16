"""Проверяющий, LADDER-01 р4: патч самопроверки к kid/ladder_read.py — правила решения В2 и В3, ворота TOST, мощность ворот и В3.
python3 test_r4_patch.py <папка kid> — код выхода 1 при провале. Убивает живых мутантов проверяющего (раунд 4), модуль не меняет.
Ожидаемые числа — свои формулы: t-хвост конечными рядами Стьюдента (Абрамовиц — Стиган 26.7.3, 26.7.4), квантиль t — биссекцией по нему,
Холм — через поправленные p, TOST — по определению, мощность — квадратурой по χ² или тем же потоком случайных чисел, но своим правилом.
Пороги — литералами PREREG (δ 0,1; ε 0,05; ρ 0,1; α 0,025; Холм 0,05 по пяти гипотезам, первый шаг 0,01), а не из констант модуля.
Стенды — мир настоящей формы (генератор р2 проверяющего); ворота и ветви «причины» поставлены точными сдвигами и растяжениями так,
чтобы каждое правило стояло у своей границы с обеих сторон."""
import json, math, os, sys, tempfile, shutil
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"))
import numpy as np
import ladder_read as R

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
def close(a, b, tol): return a is not None and b is not None and np.isfinite(float(a)) and abs(float(a) - float(b)) <= tol


# ---------------------------------------------------------------- t-распределение вторым способом (не tstat.py)
def t_sf(x, nu):
    """P(T > x) при целом nu ≥ 1: A(x|ν) = P(|T| < x) конечными рядами (А — С 26.7.3 при нечётном ν, 26.7.4 при чётном)."""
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
def t_q(p, nu):
    lo, hi = 0., 1e3
    for _ in range(200):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if 1 - t_sf(mid, nu) < p else (lo, mid)
    return (lo + hi) / 2
def p_one(x): x = np.asarray(x, float); return t_sf(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))), len(x) - 1)
def ci(x, q):  # [среднее, нижняя, верхняя] двустороннего интервала уровня 2q − 1, без округления
    x = np.asarray(x, float); h = t_q(q, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x)); return [x.mean(), x.mean() - h, x.mean() + h]
def holm_adj(ps, alpha=.05):  # поправленные p: p̃_(i) = max_{j ≤ i} min(1, (m − j)·p_(j)); отвергнуть ⟺ p̃ ≤ alpha
    m_ = len(ps); adj = [0.] * m_; run = 0.
    for i, j in enumerate(sorted(range(m_), key=lambda k: ps[k])): run = max(run, min(1., (m_ - i) * ps[j])); adj[j] = run
    return [v <= alpha + 1e-15 for v in adj]
def zstd(rng, n):  # вектор со средним ровно 0 и ст. откл. ровно 1 (ddof 1)
    z = rng.normal(0, 1, n); z = z - z.mean(); return z / z.std(ddof=1)
Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2)))
def chi2_grid(df, k=20001):  # узлы и веса квадратуры по плотности χ²(df)
    v = np.linspace(1e-9, df + 60 * math.sqrt(2 * df), k)
    f = np.exp((df / 2 - 1) * np.log(v) - v / 2 - (df / 2) * math.log(2) - math.lgamma(df / 2)); w = np.r_[np.diff(v), 0] / 2 + np.r_[0, np.diff(v)] / 2
    return v, f * w

check("0. свой t: таблица t₀,₉₇₅(9) 2,2622, t₀,₉₅(9) 1,8331, t₀,₉₉(19) 2,5395, t₀,₉₉(59) 2,3912; Коши P(T > 3) = ½ − arctg 3/π",
      abs(t_q(.975, 9) - 2.2622) < 1e-4 and abs(t_q(.95, 9) - 1.8331) < 1e-4 and abs(t_q(.99, 19) - 2.5395) < 1e-4 and abs(t_q(.99, 59) - 2.3912) < 1e-4
      and abs(t_sf(3., 1) - (.5 - math.atan(3.) / math.pi)) < 1e-14)

# ---------------------------------------------------------------- 1. числа PREREG литералами
check("1. константы PREREG: δ 0,1; ε R90alt 0,05; ρ 0,1; α В2 0,025; первый шаг Холма В3 0,05/5 = 0,01; пары К10 и ссылки",
      R.DELTA == .1 and R.EPS_NEG == .05 and R.RHO_GATE == .1 and R.ALPHA == .025 and abs(R.ALPHA_B3 - .01) < 1e-15
      and dict(R.B3_HYP) == {"L_int1": None, "L_int2": None, "L_int3": "L_int3_dmg", "L_int4": "L_int4_rand", "L_int5": None}
      and {k: v for k, v in R.CAUSE_ARMS if k in ("L_int1", "L_int2", "L_int3", "L_int4", "L_int5", "L_int3_dmg", "L_int4_rand")}
      == {"L_int1": "LR90nb", "L_int2": "LR90nb", "L_int3": "LR90", "L_int4": "LR90", "L_int5": "LR90", "L_int3_dmg": "LR90", "L_int4_rand": "LR90"})

# ---------------------------------------------------------------- 2. tost_ft у границ: ar = 0,6 у всех сидов, контрасты — среднее + s·z
rz = np.random.default_rng(41); N10 = 10; q95 = t_q(.95, 9); ar6 = np.full(N10, .6)
def ao_from_lo(lo, eps=.05): return lo + (1 + eps) * ar6 - eps       # lo = ao − (1 + ε)·ar + ε
def ao_from_hi(hi, eps=.05): return hi + (1 - eps) * ar6 + eps       # hi = ao − (1 − ε)·ar − ε
z1, z2, z3, z4, z5 = (zstd(rz, N10) for _ in range(5))
cases = {"FT +0,06 узко (выше ε) — нет": (ar6 + .06 * (1 - ar6) + 1e-4 * z1, False),
         "нижняя граница 90 % > 0, 95 % < 0 — да": (ao_from_lo(2. * .01 / math.sqrt(N10) + .01 * z2), True),
         "среднее нижнего > 0, граница < 0 — нет": (ao_from_lo(.003 + .01 * z3), False),
         "нижняя граница −1e-5 — нет": (ao_from_lo(q95 * .01 / math.sqrt(N10) - 1e-5 + .01 * z4), False),
         "среднее верхнего < 0, граница > 0 — нет": (ao_from_hi(-.003 + .01 * z5), False),
         "FT около 0 — да": (ao_from_lo(.02 + .005 * z1), True)}
bad = []
for nm, (ao, want) in cases.items():
    got, a, b = R.tost_ft(ao, ar6, .05); lo = ao - 1.05 * ar6 + .05; hi = ao - .95 * ar6 - .05; ma, mb = ci(lo, .95), ci(hi, .95)
    if got != want or not all(close(u, v, 6e-5) for u, v in zip(list(a) + list(b), ma + mb)): bad.append(f"{nm}: {got}/{want}, {a}/{[round(v, 5) for v in ma]}, {b}/{[round(v, 5) for v in mb]}")
check("2. TOST FT у границ: выше +ε, граница 90/95 %, среднее против границы с обеих сторон, граница −1e-5 (после округления до 4 знаков — 0); интервалы 90 %",
      not bad, "; ".join(bad[:3]))

# ---------------------------------------------------------------- 3. tost_gate у границ: exp 0,55, r90 0,65 (|величина| 0,1, допуск ρ·0,1 = 0,01)
ex55, r65 = np.full(N10, .55), np.full(N10, .65); w01 = .1 * (r65 - ex55)
gcases = {"верхний контраст: граница 90 % < 0, 95 % > 0 — да": (ex55 + w01 - 2.05 * .002 / math.sqrt(N10) + .002 * z1, True),
          "верхний контраст около 0 (накрывает) — нет": (ex55 + w01 + .002 * z2, False),
          "отклонение −1,5ρ — нет": (ex55 - 1.5 * w01 + 1e-5 * z3, False),
          "отклонение +1,5ρ — нет": (ex55 + 1.5 * w01 + 1e-5 * z3, False),
          "отклонение 0 — да": (ex55 + .001 * z4, True)}
bad = []
for nm, (gt, want) in gcases.items():
    got, a, b = R.tost_gate(gt, ex55, r65, .1); dev = gt - ex55; ma, mb = ci(dev + w01, .95), ci(dev - w01, .95)
    if got != want or not all(close(u, v, 6e-5) for u, v in zip(list(a) + list(b), ma + mb)): bad.append(f"{nm}: {got}/{want}, {a}/{[round(v, 5) for v in ma]}")
check("3. ворота TOST известной величины у границ: 90/95 %, верхний контраст накрывает 0, ±1,5ρ; интервалы — контрастов (got − exp) ± ρ·(r90 − exp)",
      not bad, "; ".join(bad[:3]))

# ---------------------------------------------------------------- мир настоящей формы: генератор р2 проверяющего (reviewer/rounds/2026-12-15_LADDER-01_2/selftest_read.py, строки 16–97)
SEEDS = list(range(900, 910)); CHILD = list(range(16)); A = {1: list(range(16, 24)), 2: list(range(24, 29)), 3: list(range(29, 35))}
ALL = CHILD + A[1] + A[2] + A[3]; t = np.linspace(0, 1, 121)
# угадывание по задаче; область 1: 18 — пол (плато 0,55 при c 0,5), 20 — плато ровно c + 0,15, 22 — c 0,911 (плато 1,0: прирост 0,089 < 0,1)
CH = {c: .1 for c in ALL}; CH.update({18: .5, 21: .3, 22: .911, 3: .2, 5: .3, 9: .5, 25: .2, 30: .4})
# (плато, τ) ссылки R90 по задаче
REF = {16: (.9, .10), 17: (1., .004), 18: (.55, .1), 19: (.95, .025), 20: (.25, .05), 21: (.8, .15), 22: (1., .05), 23: (.85, .2),
       24: (.9, .12), 25: (.8, .2), 26: (.95, .08), 27: (.7, .3), 28: (.9, .1), 29: (.9, .1), 30: (.85, .15), 31: (.95, .06), 32: (.75, .25), 33: (.9, .09), 34: (.8, .12)}


def curve(c, P, tau, tt=t): return c + (P - c) * (1 - np.exp(-tt / tau))
def my_auc(y): y = np.asarray(y, float); return float(np.sum((y[1:] + y[:-1]) / 2) / (len(y) - 1))
def my_ft(ao, ar): return (ao - ar) / (1 - ar)


def world(rs, kind_mul, task_tau_mul=None):
    """Матрица кривой [121 × задачи] области: τ задачи × множитель ветви × сидовый множитель."""
    out = {}
    for a, codes in A.items():
        cols = []
        for c in codes:
            P, tau = REF[c]; m = kind_mul(a) * (task_tau_mul(c) if task_tau_mul else 1.)
            cols.append(curve(CH[c], P, tau * m * rs))
        out[a] = np.stack(cols, 1)
    return out


rg = np.random.default_rng(0)
seed_mul = {s: float(np.exp(rg.normal(0, .25))) for s in SEEDS}      # сидовый разброс скорости
arm_mul = {"base": lambda a: 1.6 + .1 * a, "a_freeze": lambda a: 1.3 + .2 * a, "a_grow": lambda a: 1.1 + .05 * a, "a_dup": lambda a: 1.2,
           "g_sp": lambda a: 1.25 - .05 * a, "g_dmg": lambda a: 1.5}
noise = {(s, arm, a): float(rg.normal(0, .15)) for s in SEEDS for arm in list(arm_mul) + ["R90alt", "slow2", "slow4"] for a in A}
first_hi = {19: .55}  # у первого сида задача 19 у потолка (AUC ≥ 0,95), в среднем — нет


def life(s):
    rs = seed_mul[s]; d = {"seed": s, "areas": {str(a): v for a, v in A.items()}, "child_tasks": CHILD, "chance": {str(c): CH[c] for c in ALL}, "sec": 3000. + s}
    ttm = (lambda c: first_hi.get(c, 1.)) if s == SEEDS[0] else None
    R90 = world(rs, lambda a: 1., ttm); refs = []
    for a in A:
        refs.append({"arm": "R90", "area": a, "curve": R90[a].tolist()})
        refs.append({"arm": "R90alt", "area": a, "curve": world(rs, lambda a_: 1. + noise[(s, "R90alt", a_)] / 3, ttm)[a].tolist()})
        refs.append({"arm": "Rsize", "area": a, "curve": world(rs, lambda a_: .8 - .05 * a_, ttm)[a].tolist()})
        for k in (2, 4):
            refs.append({"arm": f"R90slow{k}", "area": a, "curve": world(rs, lambda a_: k * (1 + noise[(s, f"slow{k}", a_)] / 10), ttm)[a].tolist()})
    refs.append({"arm": "R90dmg", "area": 1, "curve": world(rs, lambda a_: 3., ttm)[1].tolist()})
    d["refs"] = refs
    # удержание: точность в конце детства и после каждой области; доля прироста падает по ветви и области
    acc0 = {c: CH[c] + (1 - CH[c]) * (.95 - .03 * (c % 5)) for c in ALL}
    d["child"] = {"info": {"L3": {"ret": {"in": {str(c): [round(acc0[c] if c in CHILD else CH[c], 6), .5] for c in ALL}}}}}
    chains = []
    for j, arm in enumerate(arm_mul):
        W = world(rs, lambda a_: arm_mul[arm](a_) * (1 + noise[(s, arm, a_)] / 5), ttm); areas = []
        for a in A:
            def acc_after(c, i):  # точность задачи c после области i
                if c in CHILD: return CH[c] + (acc0[c] - CH[c]) * (1 - (.02 + .01 * j + .002 * (c % 7)) * i)
                ac = [x for x in A if c in A[x]][0]
                if ac > i: return CH[c] + .1 + .05 * (c % 3)  # будущие: до уроков (новизна)
                learned = CH[c] + (REF[c][0] - CH[c]) * (.97 - .01 * (c % 4))
                return CH[c] + (learned - CH[c]) * (1 - (.03 + .02 * j + .01 * (c % 3) + .003 * (s - 900)) * (i - ac))
            start = {str(c): [round(acc_after(c, a - 1), 6), .5] for c in ALL}; end = {str(c): [round(acc_after(c, a), 6), .5] for c in ALL}
            areas.append({"area": a, "curve": W[a].tolist(), "ret_start": {"in": start}, "ret_end": {"in": end}})
        chains.append({"arm": arm, "areas": areas})
    d["chains"] = chains
    d["noarea"] = [{"arm": arm, "ret_end": {"in": {str(c): [round(CH[c] + (acc0[c] - CH[c]) * f, 6), .5] for c in ALL}}} for arm, f in (("g_sp_noarea", .9), ("base_noarea", .97))]
    return d


CAUSE_MUL = {"LR90": 1., "LR90nb": .6, "L_base_L1": 1.3, "L_base_L2": 1.6, "L_base_L3": 2., "L_int1": .9, "L_int2": .8, "L_int3": 1.4, "L_int3_dmg": 1.9,
             "L_int3_up": 2.2, "L_int4": 1.2, "L_int4_rand": 1.8, "L_int5": 1.95}


def cause(s, flat=False):
    rs = seed_mul[s]; d = {"seed": s, "areas": {str(a): v for a, v in A.items()}, "child_tasks": CHILD, "chance": {str(c): CH[c] for c in ALL}, "sec": 5000. + s}
    def cur(name):
        m = CAUSE_MUL[name] * (1 + noise[(s, "base", 1)] / 4 if name != "LR90" else 1.)
        if flat and name == "L_base_L3": m = 1. + noise[(s, "g_dmg", 2)] * 1.5  # разрыв около 0 с большим разбросом
        return world(rs, lambda a: m)[1].tolist()
    pz = lambda name: list(np.linspace(.1, .1 + .5 / CAUSE_MUL[name], 21))
    d["refs"] = [{"arm": n, "curve": cur(n), "probe": pz(n)} for n in ("LR90", "LR90nb")]
    d["arms"] = [{"arm": n, "curve": cur(n), "probe": pz(n)} for n in CAUSE_MUL if n not in ("LR90", "LR90nb")]
    d["child_nb"] = {"probe": list(np.linspace(.1, .4, 21))}
    return d

# ---------------------------------------------------------------- 4. мощность ворот TOST: точная квадратура и тот же поток случайных чисел, своё правило
# Контрасты пары — x + c и x − c (ранг 1): проходит ⟺ |x̄| < c − t·s/√n; x̄ ~ N(0, σ²/n), s² ~ σ²·χ²(n − 1)/(n − 1) независимо.
# P = ∫ max(0, 2Φ((c − t·σ·√(v/(n − 1))/√n)·√n/σ) − 1) f_χ²(v) dv. При c = 0,011, σ = 0,02, n = 20 мощность ≈ 0,5 (середина, где правило видно).
x30 = .02 * zstd(np.random.default_rng(43), 30); V2 = np.c_[x30 + .011, x30 - .011]; sg = float(x30.std(ddof=1))
def tost_exact(c, sg_, n):
    v, wv = chi2_grid(n - 1); tcrit = t_q(.95, n - 1)
    g = np.array([max(0., 2 * Phi((c - tcrit * sg_ * math.sqrt(x / (n - 1)) / math.sqrt(n)) * math.sqrt(n) / sg_) - 1) for x in v]); return float(np.sum(g * wv))
pe = tost_exact(.011, sg, 20); pm = R.tost_power(V2, [.011, -.011], 20, sims=100000)
def my_tost_power(V, mu, n, sims=4000, seed=0):  # тот же поток (мир — как в модуле), правило — своё: TOST 90 %, ddof 1, t₀,₉₅(n − 1)
    X = np.random.default_rng(seed).multivariate_normal(np.asarray(mu, float), np.cov(np.asarray(V, float), rowvar=False), size=(sims, n), method="svd")
    tc = t_q(.95, n - 1); ok = np.ones(sims, bool)
    for i in range(sims):
        lo_, hi_ = X[i, :, 0], X[i, :, 1]
        ok[i] = lo_.mean() - tc * lo_.std(ddof=1) / math.sqrt(n) > 0 and hi_.mean() + tc * hi_.std(ddof=1) / math.sqrt(n) < 0
    return float(ok.mean())
rv = np.random.default_rng(44); Vr = np.c_[rv.normal(.004, .006, 10), rv.normal(-.003, .006, 10)]; Vr[:, 1] += .6 * (Vr[:, 0] - Vr[:, 0].mean())
pins = [(R.tost_power(Vr, mu_, n_), my_tost_power(Vr, mu_, n_)) for mu_ in ([.004, -.004], [.003, -.002]) for n_ in (20, 60)]
check("4. мощность ворот TOST: точная квадратура (ранг 1, n = 20, середина ≈ 0,5) ±0,0065 при 100 000 опытов; тот же поток — своё правило, совпадение точное",
      abs(pm - pe) < .0065 and .3 < pe < .7 and all(a == b for a, b in pins), f"{pm:.4f} / {pe:.4f}; {pins}")

# ---------------------------------------------------------------- 5. мощность В3: точный нецентральный t при сильной корреляции разрыва и вмешательства
# G = g + σ·z; X = 0,5·(G − ḡ) + 1e-4·z' (z' ⟂ z): в мире «закрытие 1» 0,5·разрыв − X = 0,5·g + шум 1e-4 — проверка закрытия проходит всегда,
# и мощность = P(t разрыва > t₀,₉₉) = нецентральный t с λ = g·√n/σ. Без учёта корреляции дисперсия 0,5·G − X была бы 0,5σ², и мощность ниже.
zg = zstd(np.random.default_rng(45), 30); zo = zstd(np.random.default_rng(46), 30); zo = zo - (zo @ zg) / (zg @ zg) * zg; zo /= zo.std(ddof=1)
Gc = .15 + .2 * zg; Xc = .5 * (Gc - Gc.mean()) + 1e-4 * zo; lam = .15 * math.sqrt(20) / .2
def nct_sf(c, df, lam_):
    v, wv = chi2_grid(df); return float(np.sum(np.array([1 - Phi(c * math.sqrt(x / df) - lam_) for x in v]) * wv))
fe = nct_sf(t_q(.99, 19), 19, lam); fm = R.power_b3(Gc, Xc, None, 20, sims=40000)
def my_power_b3(G, X, C, n, close_x=1., close_c=0., sims=4000, seed=0, means=None, alpha=.01):  # мир — тот же поток, правило — своё
    V = np.column_stack([G, X] + ([C] if C is not None else [])); g = float(np.mean(G))
    mu = list(V.mean(0)) if means else [g, (1 - close_x) * g] + ([(1 - close_c) * g] if C is not None else [])
    Z = np.random.default_rng(seed).multivariate_normal(np.asarray(mu, float), np.cov(V, rowvar=False), size=(sims, n), method="svd")
    tc = t_q(1 - alpha, n - 1); st = lambda a: a.mean() / (a.std(ddof=1) / math.sqrt(n)); ok = 0
    for i in range(sims):
        gp = Z[i, :, 0]; o = st(gp) > tc and st(.5 * gp - Z[i, :, 1]) > tc
        if C is not None: o = o and st(.5 * gp - Z[i, :, 2]) < -tc
        ok += bool(o)
    return float(ok / sims)
rb = np.random.default_rng(47); Gr = .6 + .25 * rb.normal(size=10); Xr = .3 * Gr + .2 * rb.normal(size=10); Cr = .5 * Gr + .25 * rb.normal(size=10)
pins = [(R.power_b3(Gr, Xr, Cr, n_, close_x=cx, close_c=cc, means=mm_), my_power_b3(Gr, Xr, Cr, n_, close_x=cx, close_c=cc, means=mm_))
        for n_ in (20, 60) for cx, cc, mm_ in ((1., 0., None), (.8, .2, None), (1., 0., True))] + [(R.power_b3(Gr, Xr, None, 20), my_power_b3(Gr, Xr, None, 20))]
check("5. мощность В3: корреляция разрыва и вмешательства учтена — точный нецентральный t (±0,012, 40 000 опытов); тот же поток — своё правило, уровень 0,01, совпадение точное",
      abs(fm - fe) < .012 and .5 < fe < .95 and all(a == b for a, b in pins), f"{fm:.4f} / {fe:.4f}; {pins[:3]}")

# ---------------------------------------------------------------- 6. p односторонний: n = 2, разброс 0, малый разброс, обе стороны
pv = [R.p_upper([1., 2.], 2), R.p_upper([0., 0., 0.], 3), R.p_upper([.5] * 3, 3), R.p_upper([-.5] * 3, 3)]  # 0,5 точно представимо: разброс ровно 0 (0,2 — нет, см. test_r4_p_upper.py)
xs = [1e-4 + 5e-4 * zstd(np.random.default_rng(48), 10)] + [m_ + s_ * zstd(np.random.default_rng(49 + i), n_) for i, (m_, s_, n_) in
                                                             enumerate(((.01, .02, 10), (-.01, .02, 10), (.004, .01, 60), (-.3, .5, 20), (.05, .01, 3)))]
dif = max(abs(R.p_upper(x, len(x)) - p_one(x)) for x in xs)
check("6. p односторонний: n = 2 — t с 1 ст. св. (0,1024); разброс 0 — 1 при среднем 0, 0 при > 0, 1 при < 0; малый разброс (5e-4) и обе стороны — как t-хвост (до 1e-7)",
      close(pv[0], .5 - math.atan(3.) / math.pi, 1e-7) and pv[1:] == [1., 0., 1.] and dif < 1e-7, f"{pv}; {dif:.1e}")

# ---------------------------------------------------------------- 7. Холм: равенство на пороге каждого шага отвергает (≤), остановка
hv = (R.holm([.05 / 5, .9, .9, .9, .9]), R.holm([.05 / 5, .05 / 4, .05 / 3, .05 / 2, .05]), R.holm([.0099, .0124, .026, .03, .001]))
check("7. Холм: p ровно 0,05/(m − i) отвергается на каждом шаге; 0,026 на третьем шаге (порог 0,0167) останавливает, и 0,03 < 0,05 уже не отвергается",
      hv == ([True] + [False] * 4, [True] * 5, [True, True, False, False, True]), str(hv))

# ---------------------------------------------------------------- 8. В2 на уровне функции: NaN — провал; p 0,035 — провал; p по всем сидам
rd = np.random.default_rng(50); Gt = {f"{g}|{a}": {"tost": {"pass": True}} for a in (1, 2, 3) for g in ("neg", "slow2", "slow4")} | {f"pretrain_up|{a}": {"sign_ok": True} for a in (1, 2, 3)}
Dg = {"m": {k: list(.05 + .01 * zstd(rd, 20)) for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2")}}
d1 = R.decide_b2({"m": dict(Dg["m"], FT1=[.05])}, Gt, (1, 2, 3), arms=("m",))["m"]
x35 = t_q(1 - .035, 19) * .01 / math.sqrt(20) + .01 * zstd(rd, 20); d2 = R.decide_b2({"m": dict(Dg["m"], FT2=list(x35))}, Gt, (1, 2, 3), arms=("m",))["m"]
xR2 = list(.004 + .01 * rd.normal(size=20)); xR2[0] = -.05; d3 = R.decide_b2({"m": dict(Dg["m"], R2=xR2)}, Gt, (1, 2, 3), arms=("m",))["m"]
check("8. В2: контраст из одного сида (p NaN) — провал; p = 0,035 — провал (α 0,025); p — по всем сидам (первый сид с выбросом)",
      d1["verdict"] == "не проходит" and d1["fail"] == ["FT1"] and d2["verdict"] == "не проходит" and d2["fail"] == ["FT2"] and close(d2["p_one_sided"]["FT2"], .035, 2e-6)
      and close(d3["p_one_sided"]["R2"], p_one(xR2), 2e-6), f"{d1['verdict']} {d1['fail']}; {d2['verdict']} {d2['fail']} {d2['p_one_sided']['FT2']}; {d3['p_one_sided']['R2']}/{p_one(xR2):.6f}")

# ---------------------------------------------------------------- 9. read(): стенд ворот (жизнь) и стенд В3 (причина), исключения — фиксированные
FX = {"1": {"in_FT": [16, 21, 23], "in_all": [16, 17, 19, 20, 21, 23]}, "2": {"in_FT": A[2], "in_all": A[2]}, "3": {"in_FT": A[3], "in_all": A[3]}}
IDX = {a: [A[a].index(c) for c in FX[str(a)]["in_FT"]] for a in A}
def a_auc(cur, idx): c = np.asarray(cur, float); return float(np.mean([my_auc(c[:, j]) for j in idx]))
def rref(d, kind, a): return next(r for r in d["refs"] if r["arm"] == kind and r["area"] == a)
# ворота по областям: FT R90alt (сдвиг кривой на FT·(1 − AUC R90) по сиду) и отклонение R90slow-k в долях известной величины b = r90 − exp
FT_ALT = {1: .049, 2: -.035, 3: -.07}
F_SLOW = {(1, 2): (.07, 0.), (1, 4): (.098, 0.), (2, 2): (.15, 0.), (2, 4): (-.15, 0.), (3, 2): (.1, .002), (3, 4): (0., 0.)}  # (доля, шум AUC)
rgs = np.random.default_rng(51); ZS = {k: zstd(rgs, len(SEEDS)) for k in list(F_SLOW) + [1, 2, 3]}
def gate_world(d, i):
    d = json.loads(json.dumps(d))
    for a in A:
        r90 = np.asarray(rref(d, "R90", a)["curve"], float); ar = a_auc(r90, IDX[a])
        rref(d, "R90alt", a)["curve"] = (r90 + FT_ALT[a] * (1 - ar) + 1e-6 * ZS[a][i]).tolist()
        for k in (2, 4):
            pre = r90[: 120 // k + 1]; b = ar - a_auc(pre, IDX[a]); f, s_ = F_SLOW[(a, k)]
            rref(d, f"R90slow{k}", a)["curve"] = (np.repeat(pre, k, axis=0)[:121] + f * b + s_ * ZS[(a, k)][i]).tolist()
    return d
# причина: кривые — точное растяжение времени LR90 (множитель τ = e^K), K по сиду задан; log κ ветви против её ссылки ≈ разность K
rgc = np.random.default_rng(52); ZC = {k: zstd(rgc, len(SEEDS)) for k in ("G", "L1", "L2", "i3", "c3", "i4", "c4", "i1", "i2", "i5")}
MU1 = t_q(1 - .0135, 9) * .05 / math.sqrt(10); MU2 = t_q(.7, 9) * .05 / math.sqrt(10)
def cause_world(d, i):
    d = json.loads(json.dumps(d)); rs = seed_mul[d["seed"]]; G_ = .7 + .1 * ZC["G"][i]; nb = math.log(.6)
    K = {"LR90": 0., "LR90nb": nb, "L_base_L1": .3 + .1 * ZC["L1"][i], "L_base_L2": .5 + .1 * ZC["L2"][i], "L_base_L3": G_,
         "L_int3": .5 * G_ - (.1 + .02 * ZC["i3"][i]), "L_int3_dmg": .5 * G_ + .1 + .02 * ZC["c3"][i], "L_int3_up": G_ + .1,
         "L_int4": .5 * G_ - (.1 + .02 * ZC["i4"][i]), "L_int4_rand": .5 * G_ + .1 + .02 * ZC["c4"][i],
         "L_int1": nb + .5 * G_ - (MU1 + .05 * ZC["i1"][i]), "L_int2": nb + .5 * G_ - (MU2 + .05 * ZC["i2"][i]), "L_int5": .5 * G_ - (.35 + .1 * ZC["i5"][i])}
    for x in d["refs"] + d["arms"]: x["curve"] = world(rs, lambda a, m_=math.exp(K[x["arm"]]): m_)[1].tolist()
    return d
tmp = tempfile.mkdtemp(prefix="ladread_r4_")
fx_p = os.path.join(tmp, "fx.json"); json.dump(FX, open(fx_p, "w"))
LS, LS2, CS = [], [], []
for i, s in enumerate(SEEDS):
    dl = gate_world(life(s), i); q = os.path.join(tmp, f"l_{s}.json"); json.dump(dl, open(q, "w")); LS.append(q)
    d2_ = json.loads(json.dumps(dl)); r3 = rref(d2_, "R90", 3); r3["curve"] = (.6 - .01 * np.outer(t, np.ones(len(A[3])))).tolist()  # область 3: R90 чуть убывает
    q = os.path.join(tmp, f"l2_{s}.json"); json.dump(d2_, open(q, "w")); LS2.append(q)
    dc = cause_world(cause(s), i); q = os.path.join(tmp, f"c_{s}.json"); json.dump(dc, open(q, "w")); CS.append(q)
out = R.read(LS, CS, fixed_exclusions=FX); out2 = R.read(LS2, CS, fixed_exclusions=FX)
Ld = [json.load(open(q)) for q in LS]; Ld2 = [json.load(open(q)) for q in LS2]; Cd = [json.load(open(q)) for q in CS]

def my_gates(Lx):
    res, pre_bad, bounds = {}, [], {}
    for a in A:
        r90 = np.array([a_auc(rref(d, "R90", a)["curve"], IDX[a]) for d in Lx]); alt = np.array([a_auc(rref(d, "R90alt", a)["curve"], IDX[a]) for d in Lx])
        lo_, hi_ = alt - 1.05 * r90 + .05, alt - .95 * r90 - .05; bl, bh = ci(lo_, .95), ci(hi_, .95)
        res[f"neg|{a}"] = bl[1] > 0 and bh[2] < 0; bounds[f"neg|{a}"] = (bl, bh)
        for k in (2, 4):
            got = np.array([a_auc(np.asarray(rref(d, f"R90slow{k}", a)["curve"])[::k], IDX[a]) for d in Lx])
            exp = np.array([a_auc(np.asarray(rref(d, "R90", a)["curve"])[: 120 // k + 1], IDX[a]) for d in Lx])
            lo_, hi_ = got - exp + .1 * (r90 - exp), got - exp - .1 * (r90 - exp); bl, bh = ci(lo_, .95), ci(hi_, .95)
            res[f"slow{k}|{a}"] = bl[1] > 0 and bh[2] < 0; bounds[f"slow{k}|{a}"] = (bl, bh)
        c0 = [np.asarray(rref(d, "R90", a)["curve"], float) for d in Lx]
        fp = my_ft(np.mean([a_auc(c[12:], IDX[a]) for c in c0]), np.mean([a_auc(c[:109], IDX[a]) for c in c0])); bounds[f"pretrain_up|{a}"] = fp
        if not fp > 0: pre_bad.append(f"pretrain_up|{a}")
    failed = [f"{g}|{a}" for a in A for g in ("neg", "slow2", "slow4") if not res[f"{g}|{a}"]] + pre_bad
    return res, failed, bounds
mg, mfail, mb = my_gates(Ld); mg2, mfail2, _ = my_gates(Ld2)
want = {"neg|1": True, "neg|2": True, "neg|3": False, "slow2|1": True, "slow4|1": True, "slow2|2": False, "slow4|2": False, "slow2|3": False, "slow4|3": True}
mpre = {k: mb.pop(k) for k in [k for k in mb if k.startswith("pretrain_up")]}; _, _, mb2 = my_gates(Ld2)
bad_pre = [k for L_, o_ in ((mpre, out), ({k: v for k, v in mb2.items() if k.startswith("pretrain_up")}, out2)) for k, v in L_.items() if not close(o_["gates"][k]["FT"], v, 6e-5)]
margin = min(min(abs(bl[1]), abs(bh[2])) for bl, bh in mb.values())
bad = [k for k in want if out["gates"].get(k, {}).get("tost", {}).get("pass") != mg[k]]
bad += [f"{k} интервалы" for k, (bl, bh) in mb.items() if not all(close(u, v, 6e-5) for u, v in zip(out["gates"][k]["tost"]["lo90"] + out["gates"][k]["tost"]["hi90"], bl + bh))]
# свойство стенда: при средней R90 вместо посидовой в допуске ворота slow4|1 не прошли бы (допуск по сиду сужает разброс контраста)
r1 = np.array([a_auc(rref(d, "R90", 1)["curve"], IDX[1]) for d in Ld]); e1 = np.array([a_auc(np.asarray(rref(d, "R90", 1)["curve"])[:31], IDX[1]) for d in Ld])
g1 = np.array([a_auc(np.asarray(rref(d, "R90slow4", 1)["curve"])[::4], IDX[1]) for d in Ld]); alt_hi = ci(g1 - e1 - .1 * (r1.mean() - e1), .95)[2]
check("9а. ворота на стенде: у каждой области свои границы (FT R90alt +0,049, −0,035, −0,07; отклонение slow 0,07; 0,098; ±0,15; 0,1 с шумом; 0) — "
      "проходит / нет как TOST по определению; интервалы lo90 и hi90 — те же контрасты",
      not bad and mg == want and margin > 1e-4 and alt_hi > 1e-4, f"{bad[:4]}; запас {margin:.5f}; средняя R90: {alt_hi:.5f}")
db = out["decision_b2"]; db2 = out2["decision_b2"]
check("9б. В2 на стенде ворот: «мера не прошла ворота» у обоих способов, список провалов — все области (и область 3); убывающая R90 области 3 (FT переноса < 0) — провал переноса вверх; "
      "FT переноса вверх — сдвиг на 10 % бюджета (12 замеров из 120) по задачам FT",
      not bad_pre and all(db[m]["verdict"] == "мера не прошла ворота" and db[m]["gates_failed"] == mfail for m in ("a_freeze", "g_sp")) and mfail == ["slow2|2", "slow4|2", "neg|3", "slow2|3"]
      and all(db2[m]["gates_failed"] == mfail2 for m in ("a_freeze", "g_sp")) and "pretrain_up|3" in mfail2 and out2["gates"]["pretrain_up|3"]["sign_ok"] is False
      and -.05 < out2["gates"]["pretrain_up|3"]["FT"] < 0, f"{db['g_sp']['gates_failed']} / {mfail}; {db2['g_sp']['gates_failed']} / {mfail2}; FT {out2['gates']['pretrain_up|3']['FT']}")
# мощность ворот в отчёте: мир без смещения меры, ковариация стенда, тот же поток — своё правило
bad = []
for a in (1, 3):
    r90 = np.array([a_auc(rref(d, "R90", a)["curve"], IDX[a]) for d in Ld]); alt = np.array([a_auc(rref(d, "R90alt", a)["curve"], IDX[a]) for d in Ld])
    for e in (.025, .05, .1):
        for n_ in (20, 60):
            mine = round(my_tost_power(np.c_[alt - (1 + e) * r90 + e, alt - (1 - e) * r90 - e], [e * (1 - r90.mean()), -e * (1 - r90.mean())], n_), 3)
            if out["gates"][f"neg|{a}"]["tost_power"][str(e)][str(n_)] != mine: bad.append(f"neg|{a} ε {e} n {n_}: {out['gates'][f'neg|{a}']['tost_power'][str(e)][str(n_)]}/{mine}")
    for k in (2, 4):
        got = np.array([a_auc(np.asarray(rref(d, f"R90slow{k}", a)["curve"])[::k], IDX[a]) for d in Ld]); exp = np.array([a_auc(np.asarray(rref(d, "R90", a)["curve"])[: 120 // k + 1], IDX[a]) for d in Ld])
        for ro in (.05, .1, .2):
            mine = round(my_tost_power(np.c_[got - exp + ro * (r90 - exp), got - exp - ro * (r90 - exp)], [ro * (r90 - exp).mean(), -ro * (r90 - exp).mean()], 20), 3)
            if out["gates"][f"slow{k}|{a}"]["tost_power"][str(ro)]["20"] != mine: bad.append(f"slow{k}|{a} ρ {ro}: {out['gates'][f'slow{k}|{a}']['tost_power'][str(ro)]['20']}/{mine}")
check("9в. мощность ворот в сводке: мир без смещения меры (средние контрастов ±ε·(1 − AUC R90), ±ρ·b), ковариация сидов, своё правило на том же потоке", not bad, f"{bad[:3]}")

# В3 на стенде причины: p разрыва, закрытия, контроля — t-хвостом; p_X — наибольший; Холм 0,05; мощность — своим правилом на том же потоке
def lks(d, nm, rn):
    c = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == nm)["curve"], float); r = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == rn)["curve"], float)
    return float(np.mean([math.log(R.kappa(c[:, j], r[:, j], sym=True)) for j in IDX[1]]))
PAIRS = {"L_int1": ("LR90nb", None), "L_int2": ("LR90nb", None), "L_int3": ("LR90", "L_int3_dmg"), "L_int4": ("LR90", "L_int4_rand"), "L_int5": ("LR90", None)}
Gk = np.array([lks(d, "L_base_L3", "LR90") for d in Cd]); mine = {}; Kx = {}
for nm, (rn, cn) in PAIRS.items():
    Kx[nm] = np.array([lks(d, nm, rn) for d in Cd]); Kc = None if cn is None else np.array([lks(d, cn, "LR90") for d in Cd])
    comp = {"gap": p_one(Gk), "close_half": p_one(.5 * Gk - Kx[nm])}
    if cn: comp["control_below_half"] = p_one(Kc - .5 * Gk)
    mine[nm] = [comp, max(comp.values()), Kc]
for nm, r_ in zip(mine, holm_adj([v[1] for v in mine.values()])): mine[nm].append("причина" if r_ else "не доказано")
ob = out["decision_b3"]["hyp"]; bad = []
for nm, (comp, px, Kc, v) in mine.items():
    o = ob.get(nm, {})
    if not (o.get("control") == PAIRS[nm][1] and o.get("verdict") == v and close(o.get("p_X"), px, 2e-6) and set(o.get("p", {})) == set(comp)
            and all(close(o["p"][k], comp[k], 2e-6) for k in comp)): bad.append(f"{nm}: {o.get('verdict')}/{v}, p_X {o.get('p_X')}/{px:.6f}")
vd = {nm: mine[nm][3] for nm in mine}; p1 = mine["L_int1"][1]
check("9г. В3 на стенде: int3, int4, int5 — p ≈ 0; p_X int1 между 0,01 и 0,016 — четвёртый шаг Холма (порог 0,025) отвергает, а уровень первого шага 0,01 — нет; "
      "int5 в семье из пяти; у int5 часть сидов быстрее ссылки; вердикты, p и контроли — вторым способом", not bad and .0105 < p1 < .016 and vd == {"L_int1": "причина",
      "L_int2": "не доказано", "L_int3": "причина", "L_int4": "причина", "L_int5": "причина"} and (Kx["L_int5"] < 0).any(),
      f"p_X int1 {p1:.5f}; {vd}; {bad[:3]}")
bad = []
for nm, (comp, px, Kc, v) in mine.items():
    for n_ in (20, 60):
        a_ = round(my_power_b3(Gk, Kx[nm], Kc, n_), 3); m_ = round(my_power_b3(Gk, Kx[nm], Kc, n_, means=True), 3); h = out["power_b3"]["hyp"][nm]
        if h["alt"][str(n_)] != a_ or h["pilot_means"][str(n_)] != m_: bad.append(f"{nm}|{n_}: {h['alt'][str(n_)]}/{a_}, {h['pilot_means'][str(n_)]}/{m_}")
check("9д. мощность В3 в сводке: разрыв и ветви в симметричном log κ, контроль пары К10, мир «чистой причины» и средние стенда, уровень 0,01 — своё правило на том же потоке",
      not bad and out["power_b3"]["alpha_one_sided"] == .01, f"{bad[:3]}")
shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if OK else 1)
