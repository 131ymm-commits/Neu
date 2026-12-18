"""Проверяющий, LADDER-01 р5: патч самопроверки kid/ladder_read.py (к --selftest, test_ladder_read.py и test_ladder_read_r4.py).
Убивает моих живых мутантов р5 нового кода: хвост p_upper (точность 1e-11 к рядам Стьюдента, малые t, масштаб контраста, t = 1 при ν = 1),
ci_raw при n = 2, logk_sym_mean (неоднородные задачи, точность сетки κ), ворота В3 (знак нуля в json, интервалы и log k калибровки в json,
все сиды калибровки, ссылка калибровки — R90), подключение в read() (блокировка по калибровке, калибровка по всем сидам «жизни»).
Ожидаемые числа — свои формулы: t-хвост конечными рядами (А — С 26.7.3, 26.7.4), квантиль t — биссекцией по нему, κ — своё пересечение
на сетке в 20 раз мельче; пороги — литералами PREREG (ε 0,05; ρ 0,1; TOST 90 %). Мир настоящей формы — генератор р2 проверяющего.
python3 test_read_r5.py <папка kid> — код выхода 1 при провале."""
import json, math, os, shutil, sys, tempfile
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"))
import numpy as np
import ladder_read as R

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
def t_sf(x, nu):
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
def ci(x, q):
    x = np.asarray(x, float); h = t_q(q, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x)); return [x.mean(), x.mean() - h, x.mean() + h]
def zstd(rng, n): z = rng.normal(0, 1, n); z = z - z.mean(); return z / z.std(ddof=1)

# ---------------------------------------------------------------- 1. p_upper: точный хвост
bad = []; worst = 0.
for df in (1, 2, 3, 4, 5, 9, 19, 29, 59):
    n = df + 1; z = zstd(np.random.default_rng(df), n)
    for tt in list(np.linspace(.01, 8, 160)) + list(-np.linspace(.01, 8, 40)) + [1e-6, 1e-4, 1e-3, 3e-3, 1e-2, -1e-4]:
        x = tt / math.sqrt(n) + z; ta = float(x.mean() / (x.std(ddof=1) / math.sqrt(n))); ref = t_sf(ta, df)
        if min(ref, 1 - ref) < 1e-6: continue
        e = abs(R.p_upper(x, n) - ref); worst = max(worst, e)
        if e > 1e-11 + 1e-15 / abs(ta): bad.append((df, round(tt, 6), R.p_upper(x, n), ref))   # 1e-15/|t|: округление 1 − ν/(ν + t²) у самой формулы
check("1а. p односторонний = хвост t конечными рядами до 1e-11 + 1e-15/|t| (ν 1–59, t от 1e-6 до 8 обоих знаков; малые t — у нуля, где цепная дробь без перехода к дополнению ломается)",
      not bad, f"наибольшая ошибка {worst:.1e}; {bad[:3]}")
zz = zstd(np.random.default_rng(3), 10); sc = [R.p_upper((1.7 / math.sqrt(10) + zz) * s_, 10) for s_ in (1e-14, 1e-10, 1., 1e3)]
pc = R.p_upper(np.array([0., 1.]), 2)
p0 = [R.p_upper(np.array(v_), len(v_)) for v_ in ([-1., 1.], [-1., 0., 1.], [-2., 1., 1.], [-1e-9, 1e-9])]; pz = R.p_upper(np.zeros(5), 5)
check("1б. p не зависит от масштаба контраста (1e-14…1e3; страж разброса — только точный 0); ν = 1, t = 1: P(T > 1) = ¼ (граница перехода цепной дроби); "
      "среднее ровно 0 при разбросе > 0 — p = ½ (x = 1 у неполной беты); постоянный нулевой контраст — p 1",
      max(sc) - min(sc) < 1e-12 and abs(pc - .25) < 1e-12 and all(abs(v_ - .5) < 1e-12 for v_ in p0) and pz == 1., f"{sc}; {pc}; {p0}; {pz}")

# ---------------------------------------------------------------- 2. ci_raw: n = 2 и 90 %
c2 = R.ci_raw([0., 1.]); m2 = ci([0., 1.], .95); c10 = R.ci_raw(.3 + zstd(np.random.default_rng(4), 10)); m10 = ci(.3 + zstd(np.random.default_rng(4), 10), .95)
check("2. ci_raw: n = 2 — конечный интервал 90 % (t₀,₉₅(1) = 6,314); n = 10 — 90 % своим квантилем (до 1e-6)",
      all(np.isfinite(c2)) and all(abs(u - w) < 1e-6 for u, w in zip(c2, m2)) and all(abs(u - w) < 1e-6 for u, w in zip(c10, m10)), f"{c2} / {m2}")


# ---------------------------------------------------------------- 3. мир настоящей формы (генератор р2 проверяющего, как в test_ladder_read_r4.py)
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

# своё κ: та же модель y_o(t) = y_r(t/κ), сетка в 20 раз мельче (240 001 точка), первое пересечение средней
def my_auc(y): y = np.asarray(y, float); return float(np.sum((y[1:] + y[:-1]) / 2) / (len(y) - 1))
def first_mean(y, target, fine=240001):
    y = np.asarray(y, float); g = np.linspace(0, 1, fine); yy = np.interp(g, np.linspace(0, 1, len(y)), y)
    m = np.cumsum((yy[1:] + yy[:-1]) / 2) / (fine - 1) / g[1:]; k = np.where(m >= target)[0]; return float(g[1:][k[0]]) if len(k) else None
def my_lk(yo, yr):
    g1 = first_mean(yr, my_auc(yo))
    if g1 is not None and g1 < 1: return -math.log(g1)
    g2 = first_mean(yo, my_auc(yr)); return math.log(g2) if g2 is not None else 0.
FX = {"1": {"in_FT": [16, 21, 23], "in_all": [16, 17, 19, 20, 21, 23]}, "2": {"in_FT": A[2], "in_all": A[2]}, "3": {"in_FT": A[3], "in_all": A[3]}}
KF = [A[1].index(c) for c in FX["1"]["in_FT"]]
def my_lks(c, r): c, r = np.asarray(c, float), np.asarray(r, float); return float(np.mean([my_lk(c[:, j], r[:, j]) for j in KF]))
# 3а. logk_sym_mean: задачи растянуты по-разному (×1, ×1,5, ×3,2 и ×0,7 — быстрее): среднее по задачам, а не медиана; точность сетки κ
rs = seed_mul[SEEDS[2]]; r_ = world(rs, lambda a: 1.)[1]
het = world(rs, lambda a: 1., lambda c: {16: 1., 21: 1.5, 23: 3.2}.get(c, 1.))[1]; het2 = world(rs, lambda a: 1., lambda c: {16: .7, 21: 2.4, 23: 1.1}.get(c, 1.))[1]
ex4 = world(rs, lambda a: 4.)[1]
v = [(R.logk_sym_mean(het, r_, KF), my_lks(het, r_)), (R.logk_sym_mean(het2, r_, KF), my_lks(het2, r_)), (R.logk_sym_mean(ex4, r_, KF), my_lks(ex4, r_))]
check("3а. logk_sym_mean = среднее по задачам FT своего κ (неоднородные растяжения, ветвь быстрее на одной задаче, ×4) до 2e-4",
      all(abs(u - w) < 2e-4 for u, w in v), f"{[(round(u, 5), round(w, 5)) for u, w in v]}")

# ---------------------------------------------------------------- 4. ворота В3 прямым вызовом: стенды «жизни» и «причины»
# допуск интервалов 4e-4: округление json до 4 знаков и сетка κ; 95 % вместо 90 % сдвигает границы на 0,0027 (калибровка) и 0,0014 (нуль)
def life_g(s, dev2=0., dev4=0., alt_mul=1.):
    d = life(s); rs = seed_mul[s]
    for r in d["refs"]:
        if r["area"] != 1: continue
        if r["arm"] == "R90slow2": r["curve"] = world(rs, lambda a: 2 * math.exp(dev2))[1].tolist()
        elif r["arm"] == "R90slow4": r["curve"] = world(rs, lambda a: 4 * math.exp(dev4))[1].tolist()
        elif r["arm"] == "R90alt": r["curve"] = world(rs, lambda a: alt_mul)[1].tolist()
        elif r["arm"] == "R90": r["curve"] = world(rs, lambda a: 1.)[1].tolist()
    return d
zc = zstd(np.random.default_rng(55), len(SEEDS))
def cause_g(s, i, mu0=0., sd0=.01):
    d = cause(s); d["refs"].append({"arm": "LR90alt", "curve": world(seed_mul[s], lambda a: math.exp(mu0 + sd0 * zc[i]))[1].tolist(), "probe": d["refs"][0]["probe"]}); return d
z2, z4 = zstd(np.random.default_rng(56), len(SEEDS)), zstd(np.random.default_rng(57), len(SEEDS))   # разброс калибровки по сидам 0,02: интервал 90 % отличим от 95 %
L0 = [life_g(s, dev2=.02 * z2[i], dev4=.02 * z4[i]) for i, s in enumerate(SEEDS)]; Cp = [cause_g(s, i, .02) for i, s in enumerate(SEEDS)]
g = R.gates_b3(L0, Cp, KF)
x0 = np.array([my_lks(next(x for x in d["refs"] if x["arm"] == "LR90alt")["curve"], next(x for x in d["refs"] if x["arm"] == "LR90")["curve"]) for d in Cp])
my0 = [round(v_, 4) for v_ in ci(x0, .95)]
xk = {k: np.array([my_lks(next(r for r in d["refs"] if r["arm"] == f"R90slow{k}" and r["area"] == 1)["curve"], next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == 1)["curve"]) for d in L0]) - math.log(k) for k in (2, 4)}
myk = {k: [round(v_, 4) for v_ in ci(xk[k], .95)] for k in (2, 4)}
check("4а. ворота В3, json: нуль +0,02 — интервал 90 % нуля со знаком (LR90alt против LR90, не наоборот); интервалы отклонения калибровки (разброс 0,02 по сидам) — 90 %; log_k 0,6931 и 1,3863; прошли; без «причин» — не применены",
      g["applied"] and g["failed"] == [] and all(abs(u - w) <= 4e-4 for u, w in zip(g["null"]["ci90"], my0)) and g["null"]["ci90"][0] > .015
      and all(all(abs(u - w) <= 4e-4 for u, w in zip(g[f"slow{k}"]["dev_ci90"], myk[k])) for k in (2, 4)) and g["slow2"]["log_k"] == .6931 and g["slow4"]["log_k"] == 1.3863
      and R.gates_b3(L0, [], KF)["applied"] is False,
      f"нуль {g['null']['ci90']}/{my0}; slow2 {g['slow2']['dev_ci90']}/{myk[2]}; slow4 {g['slow4']['dev_ci90']}/{myk[4]}; log_k {g['slow2']['log_k']}, {g['slow4']['log_k']}")
C0 = [cause_g(s, i) for i, s in enumerate(SEEDS)]
Lout = [life_g(s, dev2=(.8 if i == 0 else 0.)) for i, s in enumerate(SEEDS)]           # выброс калибровки у первого сида: по всем сидам — провал, без него — прошли бы
Lalt = [life_g(s, alt_mul=1.3) for s in SEEDS]                                           # R90alt «жизни» медленнее R90: калибровка против R90 — прошла
g1, g2 = R.gates_b3(Lout, C0, KF), R.gates_b3(Lalt, C0, KF)
x2 = np.array([.8] + [0.] * 9); own_fail = not (ci(x2, .95)[1] > -.1 * math.log(2) and ci(x2, .95)[2] < .1 * math.log(2))
check("4б. калибровка — по всем сидам «жизни» (выброс +0,8 у первого — провал slow2) и против R90, а не R90alt (R90alt ×1,3 — калибровка проходит)",
      g1["failed"] == ["slow2"] and own_fail and g2["failed"] == [], f"{g1['failed']} (своё: провал {own_fail}); {g2['failed']}")

# ---------------------------------------------------------------- 5. read(): блокировка по калибровке и калибровка по всем сидам «жизни»
tmp = tempfile.mkdtemp(prefix="r5read_")
def dump(objs, tag):
    fs = []
    for d in objs: q = os.path.join(tmp, f"{tag}_{d['seed']}_{len(fs)}.json"); json.dump(d, open(q, "w")); fs.append(q)
    return fs
CF0 = dump(C0, "c0")
LF_ok = dump(L0, "l_ok"); LF_s4 = dump([life_g(s, dev4=.3) for s in SEEDS], "l_s4"); LF_half = dump([life_g(s, dev2=(.3 if i >= 5 else 0.)) for i, s in enumerate(SEEDS)], "l_half")
CF_bad = dump([cause_g(s, i, .2) for i, s in enumerate(SEEDS)], "c_bad")   # нуль +0,2 — провал нуля
o_ok, o_s4, o_half, o_two = (R.read(Lf, Cf, fixed_exclusions=FX) for Lf, Cf in ((LF_ok, CF0), (LF_s4, CF0), (LF_half, CF0), (LF_s4, CF_bad)))
vd = lambda o: {nm: o["decision_b3"]["hyp"][nm]["verdict"] for nm in o["decision_b3"]["hyp"]}
px = lambda o: {nm: o["decision_b3"]["hyp"][nm]["p_X"] for nm in o["decision_b3"]["hyp"]}
check("5. read(): провал только калибровки ×4 (+0,3 при ρ·log 4 = 0,139) — у всех пяти «мера не прошла ворота», gates_failed = [slow4]; калибровка ×2 с отклонением "
      "+0,3 у половины сидов (5 из 10) — провал slow2 по всем сидам «жизни»; p_X те же, что без провала",
      o_ok["decision_b3"]["gates_failed"] == [] and "мера не прошла ворота" not in vd(o_ok).values()
      and o_s4["decision_b3"]["gates_failed"] == ["slow4"] and set(vd(o_s4).values()) == {"мера не прошла ворота"}
      and o_half["decision_b3"]["gates_failed"] == ["slow2"] and set(vd(o_half).values()) == {"мера не прошла ворота"}
      and px(o_s4) == px(o_ok) == px(o_half), f"{o_ok['decision_b3']['gates_failed']}, {o_s4['decision_b3']['gates_failed']}, {o_half['decision_b3']['gates_failed']}; {vd(o_s4)}")
check("5б. read(), json: два провала (нуль +0,2 и калибровка ×4) — gates_failed = [null, slow4] целиком; gates_b3.eps = 0,05, rho = 0,1 (буква PREREG §3.3)",
      o_two["decision_b3"]["gates_failed"] == ["null", "slow4"] and o_two["gates_b3"]["failed"] == ["null", "slow4"] and set(vd(o_two).values()) == {"мера не прошла ворота"}
      and o_ok["gates_b3"]["eps"] == .05 and o_ok["gates_b3"]["rho"] == .1, f"{o_two['decision_b3']['gates_failed']}; eps {o_ok['gates_b3']['eps']}, rho {o_ok['gates_b3']['rho']}")
shutil.rmtree(tmp, ignore_errors=True)   # json стендов ≈ 40 МБ на прогон
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if OK else 1)
