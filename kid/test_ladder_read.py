# Автор — Независимый проверяющий, LADDER-01 р2 (reviewer/rounds/2026-12-15_LADDER-01_2/selftest_read.py); перенесено в kid/ без изменений (его находка № 1, вердикт «верно»).
"""LADDER-01, раунд 2 проверяющего: самопроверка read() из kid/ladder_read.py на мире настоящей формы (патч к --selftest).
python3 selftest_read.py <папка kid> — код выхода 1 при провале. Мир: 10 сидов, 121 точка кривой, 3 области (8, 5, 6 задач),
все ветви «жизни» и «причины», задачи у потолка, у пола, на границах порогов, угадывание 0,911, неравные разности по сидам.
Ожидаемые значения считает этот файл своими формулами; пороги — литералами из PILOT_PLAN.md (δ 0,1; удержание 0,9;
потолок 0,95; пол 0,1; α 0,025 на проверку; мощность 0,8; n в [20, 60]) и таблицы t, а не из констант модуля."""
import json, math, os, sys, tempfile
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"))
import numpy as np
import ladder_read as R

OK = True
def check(name, cond, extra=""):
    global OK; OK &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
def close(a, b, tol=1.5e-4): return a is not None and b is not None and abs(float(a) - float(b)) <= tol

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


tmp = tempfile.mkdtemp(prefix="ladread_")
LF = [];  CF = []; CF2 = []
for s in SEEDS:
    for lst, nm, obj in ((LF, "life", life(s)), (CF, "cause", cause(s)), (CF2, "cflat", cause(s, True))):
        p = os.path.join(tmp, f"{nm}_{s}.json"); json.dump(obj, open(p, "w")); lst.append(p)
out = R.read(LF, CF)
Ld = [json.load(open(p)) for p in LF]; Cd = [json.load(open(p)) for p in CF]

# ---------------------------------------------------------------- 1. формулы литералами
check("R1. трапеция: [0; 0,5; 1] → 0,5; правая сумма дала бы 0,75", close(R.auc([0, .5, 1]), .5, 1e-12))
check("R2. FT(0,8; 0,75) = 0,2; контраст D(0,7; 0,75) = 0,7 − 1,1·0,75 + 0,1 = −0,025", close(R.ft(.8, .75), .2, 1e-12) and close(R.d_ft(.7, .75), -.025, 1e-12))
check("R3. удержание: доля 0,91 → D > 0, доля 0,89 → D < 0 (порог 0,9)", R.d_ret(.1 + .91 * .8, .9, .1) > 0 and R.d_ret(.1 + .89 * .8, .9, .1) < 0)
check("R4. плато — среднее последних 13 из 121 точки", close(R.tail(np.arange(121.)), np.mean(np.arange(108., 121.)), 1e-12))

# ---------------------------------------------------------------- 2. исключения по средней по сидам ссылке R90
excl = {}
for a, codes in A.items():
    Am = np.mean([[my_auc(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:, j]) for j in range(len(codes))] for d in Ld], 0)
    Pm = np.mean([[np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[-13:, j].mean() for j in range(len(codes))] for d in Ld], 0)
    ka = [j for j in range(len(codes)) if Pm[j] - CH[codes[j]] >= .1]; kf = [j for j in ka if Am[j] < .95]; excl[a] = (kf, ka, Am, Pm)
e1 = out["exclusions"]["1"]
check("R5. исключения области 1: у потолка 17 — вне FT; пол 18 и 22 (угадывание 0,911) — вне всего; 19 (AUC ≈ 0,92) и 20 (прирост 0,15) — в мере",
      e1["in_FT"] == [A[1][j] for j in excl[1][0]] == [16, 19, 20, 21, 23] and e1["in_all"] == [A[1][j] for j in excl[1][1]] == [16, 17, 19, 20, 21, 23],
      f"{e1['in_FT']} / {e1['in_all']}; AUC 19 = {excl[1][2][3]:.4f}, прирост 20 = {excl[1][3][4] - .1:.4f}")
check("R6. таблица исключений: AUC ссылки и плато — средние по 10 сидам (задача 19: у первого сида AUC ≥ 0,95)",
      all(close(e1["tasks"][str(c)]["auc_ref"], excl[1][2][j]) and close(e1["tasks"][str(c)]["plateau"], excl[1][3][j]) for j, c in enumerate(A[1])))
for a in (2, 3): check(f"R5{a}. исключения области {a}", out["exclusions"][str(a)]["in_FT"] == [A[a][j] for j in excl[a][0]] and out["exclusions"][str(a)]["in_all"] == [A[a][j] for j in excl[a][1]])

# ---------------------------------------------------------------- 3. новизна: base до уроков минус угадывание; замена при > 0,1
for a, codes in A.items():
    g = np.mean([[d["chains"][0]["areas"][a - 1]["ret_start"]["in"][str(c)][0] - CH[c] for c in codes] for d in Ld], 0)
    check(f"R7. новизна области {a}: среднее {g.mean():.4f}, замена {g.mean() > .1}", close(out["novelty"][str(a)]["mean"], g.mean()) and out["novelty"][str(a)]["replace"] == bool(g.mean() > .1))

# ---------------------------------------------------------------- 4. FT ветвей: своя ссылка (Rsize у (а)), своя область, задачи в FT, отношение средних
def area_my(curve_, idx): c = np.asarray(curve_); return float(np.mean([my_auc(c[:, j]) for j in idx]))
bad = []
for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
    for a in A:
        kf = excl[a][0]; rk = "Rsize" if arm.startswith("a_") else "R90"
        ao = np.array([area_my(next(x for x in d["chains"] if x["arm"] == arm)["areas"][a - 1]["curve"], kf) for d in Ld])
        ar = np.array([area_my(next(r for r in d["refs"] if r["arm"] == rk and r["area"] == a)["curve"], kf) for d in Ld])
        o = out["FT"][f"{arm}|{a}"]; D = ao - 1.1 * ar + .1; h = 2.262 * D.std(ddof=1) / math.sqrt(10)
        if not (close(o["FT"], my_ft(ao.mean(), ar.mean())) and close(o["auc_o"], ao.mean()) and close(o["auc_r"], ar.mean()) and close(o["D"][0], D.mean())
                and close(o["D"][1], D.mean() - h, 2e-4) and close(o["D_sd"], D.std(ddof=1))): bad.append(f"{arm}|{a}")
check("R8. FT и контраст D каждой ветви и области (t₀,₉₇₅ при 9 ст. св. = 2,262)", not bad, f"расхождения: {bad}")

# ---------------------------------------------------------------- 5. ворота: свежая против свежей, замедленные, перенос вверх
g = out["gates"]; bad = []
for a in A:
    kf = excl[a][0]; r90 = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], kf) for d in Ld])
    alt = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90alt" and r["area"] == a)["curve"], kf) for d in Ld])
    if not close(g[f"neg|{a}"]["FT"], my_ft(alt.mean(), r90.mean())): bad.append(f"neg|{a}")
    for k, npts in ((2, 61), (4, 31)):
        # с патчем проверяющего (функция slow_gate) got — по каждой k-й точке замедленной кривой (та же сетка, что у префикса);
        # без него — по всем точкам, как в коде 361a8dc3 (ошибка сетки — находка р2)
        sub = slice(None, None, k) if hasattr(R, "slow_gate") else slice(None)
        got = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == f"R90slow{k}" and r["area"] == a)["curve"])[sub], kf) for d in Ld])
        exp = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:npts], kf) for d in Ld])
        o = g[f"slow{k}|{a}"]
        if not (close(o["FT_got"], my_ft(got.mean(), r90.mean())) and close(o["FT_exp"], my_ft(exp.mean(), r90.mean())) and close(o["dev_auc"][0], (got - exp).mean())): bad.append(f"slow{k}|{a}")
    pre = np.array([(area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[12:], kf),
                     area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:109], kf)) for d in Ld])
    if not (close(g[f"pretrain_up|{a}"]["FT"], my_ft(pre[:, 0].mean(), pre[:, 1].mean())) and g[f"pretrain_up|{a}"]["sign_ok"]): bad.append(f"pre|{a}")
check("R9. ворота: R90alt против R90, R90slow2/4 против префикса R90 из 61 и 31 точки, перенос вверх на 12 точек", not bad, f"расхождения: {bad}")

# ---------------------------------------------------------------- 6. удержание после области 3: детство (16 задач), области 1 и 2 (задачи «в мере»)
bad = []; groups = {0: CHILD, 1: [A[1][j] for j in excl[1][1]], 2: [A[2][j] for j in excl[2][1]]}
for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
    for j, codes in groups.items():
        cj = float(np.mean([CH[c] for c in codes])); Rv, Rjj = [], []
        for d in Ld:
            cc = next(x for x in d["chains"] if x["arm"] == arm); e3 = cc["areas"][2]["ret_end"]["in"]
            b = d["child"]["info"]["L3"]["ret"]["in"] if j == 0 else cc["areas"][j - 1]["ret_end"]["in"]
            Rv.append(np.mean([e3[str(c)][0] for c in codes])); Rjj.append(np.mean([b[str(c)][0] for c in codes]))
        Rv, Rjj = np.array(Rv), np.array(Rjj); D = (Rv - cj) - .9 * (Rjj - cj); o = out["retention"][f"{arm}|{j}"]
        if not (close(o["share"], (Rv.mean() - cj) / (Rjj.mean() - cj)) and close(o["D"][0], D.mean()) and close(o["D_sd"], D.std(ddof=1))): bad.append(f"{arm}|{j}")
check("R10. удержание: доля прироста над угадыванием и контраст (порог 0,9) по трём группам", not bad, f"расхождения: {bad}")

# ---------------------------------------------------------------- 7. мощность правила: ключи, μ при FT = 0 и доле удержания 0,95, разбросы
bad = []
for arm in ("a_freeze", "g_sp"):
    pw = out["power"][arm]; keys = ["FT1", "FT2", "FT3", "R0", "R1", "R2"]
    mu = [.1 * (1 - out["FT"][f"{arm}|{a}"]["auc_r"]) for a in (1, 2, 3)]
    for j, codes in groups.items():
        cj = float(np.mean([CH[c] for c in codes]))
        Rjj = [np.mean([(d["child"]["info"]["L3"]["ret"]["in"] if j == 0 else next(x for x in d["chains"] if x["arm"] == arm)["areas"][j - 1]["ret_end"]["in"])[str(c)][0] for c in codes]) for d in Ld]
        mu.append(.05 * (np.mean(Rjj) - cj))
    if not (pw["keys"] == keys and all(close(x, y) for x, y in zip(pw["mu_alt"], mu)) and 20 <= pw["n"] <= 60): bad.append(arm)
check("R11. мощность: шесть проверок, μ = 0,1·(1 − AUC ссылки) и 0,05·(R_jj − c)", not bad, f"{bad}; {[out['power'][a]['mu_alt'] for a in ('a_freeze', 'g_sp')]}")

# ---------------------------------------------------------------- 8. мощность и выбор n на простых случаях (одна проверка, α = 0,025 односторонне)
p0, _ = R.power_iu([0.], [[1.]], 20, sims=20000)
check("R12. уровень одной проверки при нулевом эффекте — 0,025 (Монте-Карло 20 000, допуск 0,006)", abs(p0 - .025) < .006, f"{p0:.4f}")
nb, pb, _ = R.choose_n([2.], [[1.]]); ns, ps, _ = R.choose_n([.2], [[1.]]); nm, pm, _ = R.choose_n([.55], [[1.]])
pm_1, _ = R.power_iu([.55], [[1.]], nm - 1)
check("R13. выбор n: большой эффект → 20 (нижняя граница); малый → 60 (верхняя), мощность < 0,8; средний — первое n с мощностью ≥ 0,8",
      nb == 20 and ns == 60 and ps < .8 and pm >= .8 and (nm == 20 or pm_1 < .8) and 20 < nm < 60, f"{nb}, {ns} ({ps:.2f}), {nm} ({pm:.3f}; при n − 1 {pm_1:.3f})")

# ---------------------------------------------------------------- 9. причина: разрыв на L3, доза, доли закрытия, своя ссылка int1/int2
kf1 = excl[1][0]
def aa(d, name): return area_my(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], kf1)
G = np.array([aa(d, "LR90") - aa(d, "L_base_L3") for d in Cd]); hG = 2.262 * G.std(ddof=1) / math.sqrt(10)
check("R14. разрыв G = AUC LR90 − AUC L_base_L3 (задачи FT области 1), интервал t", close(out["gap_L3"]["G"][0], G.mean()) and close(out["gap_L3"]["G"][1], G.mean() - hG, 2e-4)
      and out["gap_L3"]["no_gap"] == bool(G.mean() - hG <= 0))
check("R15. доза: разрыв по L1, L2, L3", all(close(out["gap_dose"][Lx][0], np.mean([aa(d, "LR90") - aa(d, f"L_base_{Lx}") for d in Cd])) for Lx in ("L1", "L2", "L3")))
bad = []
for name, rn in (("L_int1", "LR90nb"), ("L_int2", "LR90nb"), ("L_int3", "LR90"), ("L_int3_dmg", "LR90"), ("L_int3_up", "LR90"), ("L_int4", "LR90"), ("L_int4_rand", "LR90"), ("L_int5", "LR90")):
    Gi = np.array([aa(d, rn) - aa(d, name) for d in Cd]); o = out["closure"][name]
    if not (close(o["closure"], 1 - Gi.mean() / G.mean()) and close(o["D_half"][0], (.5 * G - Gi).mean())): bad.append(name)
check("R16. доля закрытия 1 − G_i/G и контраст ½·G − G_i; у int1 и int2 — ссылка без тормозов", not bad, f"расхождения: {bad}")
out2 = R.read(LF, CF2)  # read([], CF2) падает в исключениях (находка раунда)
G2 = np.array([aa(json.load(open(p)), "LR90") - aa(json.load(open(p)), "L_base_L3") for p in CF2])
check("R17. «разрыва нет» по нижней границе интервала: среднее > 0, граница ≤ 0 → «нет»", G2.mean() > 0 and G2.mean() - 2.262 * G2.std(ddof=1) / math.sqrt(10) <= 0 and out2["gap_L3"]["no_gap"] is True,
      f"G {G2.mean():.4f}, граница {G2.mean() - 2.262 * G2.std(ddof=1) / math.sqrt(10):.4f}")
pzv = {n: np.mean([my_auc(np.linspace(.1, .1 + .5 / CAUSE_MUL[n], 21)) for _ in Cd]) for n in CAUSE_MUL if n != "LR90nb"}
check("R18. зонд: AUC по ветвям и детству без тормозов", all(close(out["probe_auc"][n], v) for n, v in pzv.items()) and close(out["probe_auc"]["child_nb_L3"], my_auc(np.linspace(.1, .4, 21))))
# ---------------------------------------------------------------- автор, по р3 № 10 проверяющего: списки задач из PREREG, без пересчёта по сидам
ex0 = out["exclusions"]; fx = {a: {"in_FT": v["in_FT"][:-1] or v["in_FT"], "in_all": v["in_all"]} for a, v in ex0.items()}  # другой список: без последней задачи FT
out_fx = R.read(LF, CF, fx)
same_lists = all(out_fx["exclusions"][a]["in_FT"] == fx[a]["in_FT"] and out_fx["exclusions"][a]["in_all"] == fx[a]["in_all"] for a in fx)
moved = any(out_fx["FT"][k]["auc_r"] != out["FT"][k]["auc_r"] for k in out["FT"] if fx[k.split("|")[1]]["in_FT"] != ex0[k.split("|")[1]]["in_FT"])
check("R19. исключения из PREREG: списки берутся как заданы, мера FT считается по ним (а не по пересчёту на данных сидах)", same_lists and moved)
# ---------------------------------------------------------------- автор, по своим живым мутантам R-M9, R-M11…R-M14 (ворота 5, 16.12.2026)
AR = {"a_freeze", "a_grow", "a_dup"}; LF3 = []
for p_, d in zip(LF, Ld):  # склейка: lifeA — (а) и Rsize, детство ниже на 0,05 по задачам детства; lifeB — остальное
    cA = json.loads(json.dumps(d["child"])); cA["fp"] = {"L3": "fa"}
    for c in CHILD: cA["info"]["L3"]["ret"]["in"][str(c)][0] -= .05
    hA = dict(d, part="lifeA", cpu="X", child=cA, chains=[x for x in d["chains"] if x["arm"] in AR], refs=[r for r in d["refs"] if r["arm"] == "Rsize"], noarea=[])
    hB = dict(d, part="lifeB", cpu="Y", child=dict(d["child"], fp={"L3": "fb"}), chains=[x for x in d["chains"] if x["arm"] not in AR], refs=[r for r in d["refs"] if r["arm"] != "Rsize"])
    for nm, h in (("lifeA", hA), ("lifeB", hB)):
        q = os.path.join(tmp, f"{nm}_{d['seed']}.json"); json.dump(h, open(q, "w")); LF3.append(q)
out3 = R.read(LF3, CF); bad = []
for arm in ("a_freeze", "base"):
    cj = float(np.mean([CH[c] for c in CHILD])); Rv, Rjj = [], []
    for d in Ld:
        e3 = next(x for x in d["chains"] if x["arm"] == arm)["areas"][2]["ret_end"]["in"]; b = d["child"]["info"]["L3"]["ret"]["in"]
        Rv.append(np.mean([e3[str(c)][0] for c in CHILD])); Rjj.append(np.mean([b[str(c)][0] - (.05 if arm in AR else 0.) for c in CHILD]))
    if not close(out3["retention"][f"{arm}|0"]["share"], (np.mean(Rv) - cj) / (np.mean(Rjj) - cj)): bad.append(arm)
check("R20. склейка половин: R0 у (а) — от детства lifeA (здесь ниже на 0,05), у base — от детства lifeB", not bad, f"расхождения: {bad}")
# скорость: порог c + 0,9·(плато ссылки − c), плато — среднее по сидам последних 13 точек своей ссылки; доля бюджета до первой точки ≥ порога
bad = []
for arm, rk in (("base", "R90"), ("a_freeze", "Rsize")):
    for j in excl[1][1]:
        c = A[1][j]; P = np.mean([np.asarray(next(r for r in d["refs"] if r["arm"] == rk and r["area"] == 1)["curve"])[-13:, j].mean() for d in Ld]); thr = CH[c] + .9 * (P - CH[c])
        fr, so = [], []
        for d in Ld:
            y = np.asarray(next(x for x in d["chains"] if x["arm"] == arm)["areas"][0]["curve"])[:, j]; k = [i for i in range(len(y)) if y[i] >= thr]
            fr.append(k[0] / 120 if k else 1.); so.append(1. if k else 0.)
        o = out["speed"][f"{arm}|1"]["per_task"][str(c)]
        if not (close(o[0], np.mean(fr)) and close(o[1], np.mean(so))): bad.append(f"{arm}|{c}")
check("R21. скорость: порог 0,9 пути от угадывания до плато своей ссылки (Rsize у (а)), доля бюджета и доля решённых", not bad, f"расхождения: {bad}")
# разрыв «без задачи»: среднее по задачам FT области 1, кроме одной
bad = []
for j in excl[1][0]:
    for Lx in ("L1", "L3"):
        v = [np.mean([my_auc(np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == "LR90")["curve"])[:, i]) -
                      my_auc(np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == f"L_base_{Lx}")["curve"])[:, i]) for i in excl[1][0] if i != j]) for d in Cd]
        if not close(out["gap_without"][str(A[1][j])][Lx][0], np.mean(v)): bad.append(f"{A[1][j]}|{Lx}")
check("R22. разрыв без одной задачи FT: среднее по остальным задачам", not bad, f"расхождения: {bad}")
# ИОИ: по замеру в конце области i (ret_end), незнание 1 − точность, самообман max(0, уверенность − точность)
bad = []
for arm in ("base", "g_sp"):
    for i in (1, 3):
        for j, codes in ((0, CHILD), (1, [A[1][k] for k in excl[1][1]])):
            e = [next(x for x in d["chains"] if x["arm"] == arm)["areas"][i - 1]["ret_end"]["in"] for d in Ld]
            ig = np.mean([np.mean([1 - ee[str(c)][0] for c in codes]) for ee in e]); sd_ = np.mean([np.mean([max(0., ee[str(c)][1] - ee[str(c)][0]) for c in codes]) for ee in e])
            o = out["ioi"][f"{arm}|after{i}|{j}"]
            if not (close(o[0], ig) and close(o[1], sd_)): bad.append(f"{arm}|after{i}|{j}")
check("R23. ИОИ: незнание и самообман по замеру в конце области (не в начале)", not bad, f"расхождения: {bad}")
# нуль шкалы: LR90alt — точное растяжение LR90 по задачам (×0,5 и ×2 через одну); симметричный и усечённый log κ
mt = {c: (.5 if k % 2 else 2.) for k, c in enumerate(A[1])}; CF4 = []
for p_, d in zip(CF, Cd):
    alt = world(seed_mul[d["seed"]], lambda a: 1., lambda c: mt.get(c, 1.))[1].tolist()
    q = os.path.join(tmp, f"calt_{d['seed']}.json"); json.dump(dict(d, refs=d["refs"] + [{"arm": "LR90alt", "curve": alt, "probe": d["refs"][0]["probe"]}]), open(q, "w")); CF4.append(q)
out4 = R.read(LF, CF4); C4 = [json.load(open(q)) for q in CF4]
def lk(d, sym):
    c = np.asarray(next(x for x in d["refs"] if x["arm"] == "LR90alt")["curve"]); r = np.asarray(next(x for x in d["refs"] if x["arm"] == "LR90")["curve"])
    return np.mean([math.log(R.kappa(c[:, j], r[:, j], sym=sym)) for j in excl[1][0]])
es, et = np.mean([lk(d, True) for d in C4]), np.mean([lk(d, False) for d in C4])
ls = np.mean([math.log(mt[A[1][j]]) for j in excl[1][0]]); lt = np.mean([max(0., math.log(mt[A[1][j]])) for j in excl[1][0]])  # растяжение известно: κ = множитель τ
check("R24. нуль шкалы log κ (LR90alt против LR90): симметричный и усечённый — каждый своей формулой, оба у известного растяжения (±0,02), и они различаются",
      "null_logkappa_sym" in out4 and close(out4["null_logkappa_sym"][0], es) and close(out4["null_logkappa_trunc"][0], et) and abs(es - et) > .05
      and abs(es - ls) < .02 and abs(et - lt) < .02, f"симм. {es:.4f} (растяжение {ls:.4f}), усеч. {et:.4f} (растяжение {lt:.4f})")
# нуль шкалы на ссылках «жизни»: R90alt мира — растяжение R90 одним множителем (1 + шум/3) на все задачи области и сида, κ = множитель
bad = []; gap = []; rows = []
for a in A:
    if not excl[a][0]: continue
    ls = np.mean([math.log(1. + noise[(d["seed"], "R90alt", a)] / 3) for d in Ld]); lt = np.mean([max(0., math.log(1. + noise[(d["seed"], "R90alt", a)] / 3)) for d in Ld])
    o = out["null_logkappa_life"][str(a)]; gap.append(abs(ls - lt)); rows.append(f"{a}: {o['sym'][0]} / {ls:.4f}, {o['trunc'][0]} / {lt:.4f}")
    if not (abs(o["sym"][0] - ls) < .004 and abs(o["trunc"][0] - lt) < .004): bad.append(rows[-1])
check("R25. нуль шкалы log κ на ссылках «жизни»: симметричный и усечённый — у известного растяжения (±0,004; разница шкал больше 0,016 хотя бы в одной области)",
      not bad and max(gap) > .016, "; ".join(rows))
LF5 = []  # R90alt области 1 — растяжение по задачам (×2 и ×0,5 через одну): среднее берётся по задачам FT, а не по всем в мере
for p_, d in zip(LF, Ld):
    rs = seed_mul[d["seed"]]; ttm = (lambda c: first_hi.get(c, 1.)) if d["seed"] == SEEDS[0] else (lambda c: 1.)
    alt1 = world(rs, lambda a: 1., lambda c: mt.get(c, 1.) * ttm(c))[1].tolist()
    q = os.path.join(tmp, f"lalt_{d['seed']}.json"); json.dump(dict(d, refs=[dict(r, curve=alt1) if (r["arm"] == "R90alt" and r["area"] == 1) else r for r in d["refs"]]), open(q, "w")); LF5.append(q)
o5 = R.read(LF5, CF)["null_logkappa_life"]["1"]
ls = np.mean([math.log(mt[A[1][j]]) for j in excl[1][0]]); lt = np.mean([max(0., math.log(mt[A[1][j]])) for j in excl[1][0]])
check("R26. нуль шкалы на ссылках «жизни» — по задачам FT своей области: растяжение по задачам ×2 и ×0,5 (±0,01)",
      abs(o5["sym"][0] - ls) < .01 and abs(o5["trunc"][0] - lt) < .01, f"симм. {o5['sym'][0]} / {ls:.4f}, усеч. {o5['trunc'][0]} / {lt:.4f}")
# мощность ворот R90alt: контрасты почти полностью коррелированы, формула 2Φ(c√n/σ − t) − 1, c = ε·(1 − среднее AUC R90), σ — ст. откл. alt − R90
Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2))); bad = []
for a in A:
    kf = excl[a][0]; r90 = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], kf) for d in Ld])
    alt = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90alt" and r["area"] == a)["curve"], kf) for d in Ld]); sg = float((alt - r90).std(ddof=1))
    tp = out["gates"][f"neg|{a}"]["tost_power"]
    for e, key in ((.025, "0.025"), (.05, "0.05"), (.1, "0.1")):
        for n, t_ in ((20, 1.729), (40, 1.685), (60, 1.671)):
            f_ = max(0., 2 * Phi(e * (1 - r90.mean()) * math.sqrt(n) / sg - t_) - 1)
            if abs(tp[key][str(n)] - f_) > .05: bad.append(f"{a}|{key}|{n}: {tp[key][str(n)]} / {f_:.3f}")
check("R27. мощность ворот R90alt по допускам ε и n — у формулы для коррелированных контрастов (±0,05)", not bad, f"расхождения: {bad[:4]}")
bad = []  # то же у замедленных ссылок: c = ρ·среднее (R90 − exp), σ — ст. откл. got − exp; got — каждая k-я точка, exp — префикс R90
for a in A:
    kf = excl[a][0]; r90 = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], kf) for d in Ld])
    for k, npts in ((2, 61), (4, 31)):
        got = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == f"R90slow{k}" and r["area"] == a)["curve"])[::k], kf) for d in Ld])
        exp = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:npts], kf) for d in Ld])
        sg = float((got - exp).std(ddof=1)); tp = out["gates"][f"slow{k}|{a}"]["tost_power"]
        for ro, key in ((.05, "0.05"), (.1, "0.1"), (.2, "0.2")):
            for n, t_ in ((20, 1.729), (40, 1.685)):
                f_ = max(0., 2 * Phi(ro * (r90 - exp).mean() * math.sqrt(n) / sg - t_) - 1)
                if abs(tp[key][str(n)] - f_) > .05: bad.append(f"slow{k}|{a}|{key}|{n}: {tp[key][str(n)]} / {f_:.3f}")
check("R27б. мощность ворот R90slow2/4 по допускам ρ и n — у формулы (±0,05)", not bad, f"расхождения: {bad[:4]}")
# мощность ворот в мире с промежуточной мощностью (≈ 0,7 при n = 20): R90alt = R90 + сдвиг сида δ, R90slow_k — префикс R90 + сдвиг (каждая k-я точка)
rg8 = np.random.default_rng(8); z8 = {(s_, g_): float(rg8.normal()) for s_ in SEEDS for g_ in ("alt", "slow2", "slow4")}; sig8 = {}
for a in A:
    kf = excl[a][0]; r90m = np.mean([area_my(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], kf) for d in Ld])
    sig8[("alt", a)] = .05 * (1 - r90m) * math.sqrt(20) / (1.729 + 1)
    for k, npts in ((2, 61), (4, 31)):
        em = np.mean([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:npts], kf) for d in Ld])
        sig8[(f"slow{k}", a)] = .1 * (r90m - em) * math.sqrt(20) / (1.729 + 1)
LF8 = []
for d in Ld:
    rf = []
    for r in d["refs"]:
        a = r.get("area"); c = np.asarray(r["curve"])
        if r["arm"] == "R90alt":
            c = np.asarray(next(x for x in d["refs"] if x["arm"] == "R90" and x["area"] == a)["curve"]) + sig8[("alt", a)] * z8[(d["seed"], "alt")]
        elif r["arm"] in ("R90slow2", "R90slow4"):
            k = int(r["arm"][-1]); npts = 120 // k + 1; r9 = np.asarray(next(x for x in d["refs"] if x["arm"] == "R90" and x["area"] == a)["curve"])
            c = np.repeat(r9[:npts] + sig8[(f"slow{k}", a)] * z8[(d["seed"], f"slow{k}")], k, axis=0)[:121]
        rf.append(dict(r, curve=c.tolist()))
    q = os.path.join(tmp, f"lg8_{d['seed']}.json"); json.dump(dict(d, refs=rf), open(q, "w")); LF8.append(q)
g8 = R.read(LF8, CF)["gates"]; bad = []; mids = 0
for a in A:
    kf = excl[a][0]; L8 = [json.load(open(q)) for q in LF8]
    r90 = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], kf) for d in L8])
    alt = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "R90alt" and r["area"] == a)["curve"], kf) for d in L8]); sg = float((alt - r90).std(ddof=1))
    for e, key in ((.025, "0.025"), (.05, "0.05"), (.1, "0.1")):
        for n, t_ in ((20, 1.729), (40, 1.685)):
            f_ = max(0., 2 * Phi(e * (1 - r90.mean()) * math.sqrt(n) / sg - t_) - 1); mids += .2 < f_ < .9
            if abs(g8[f"neg|{a}"]["tost_power"][key][str(n)] - f_) > .05: bad.append(f"neg|{a}|{key}|{n}: {g8[f'neg|{a}']['tost_power'][key][str(n)]} / {f_:.3f}")
    for k, npts in ((2, 61), (4, 31)):
        got = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == f"R90slow{k}" and r["area"] == a)["curve"])[::k], kf) for d in L8])
        exp = np.array([area_my(np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"])[:npts], kf) for d in L8])
        sg = float((got - exp).std(ddof=1))
        for ro, key in ((.05, "0.05"), (.1, "0.1"), (.2, "0.2")):
            for n, t_ in ((20, 1.729), (40, 1.685)):
                f_ = max(0., 2 * Phi(ro * (r90 - exp).mean() * math.sqrt(n) / sg - t_) - 1); mids += .2 < f_ < .9
                if abs(g8[f"slow{k}|{a}"]["tost_power"][key][str(n)] - f_) > .05: bad.append(f"slow{k}|{a}|{key}|{n}: {g8[f'slow{k}|{a}']['tost_power'][key][str(n)]} / {f_:.3f}")
check("R27в. мощность ворот в мире с промежуточной мощностью: R90alt и R90slow2/4 — у формулы (±0,05)", not bad and mids >= 6, f"промежуточных случаев {mids}; расхождения: {bad[:4]}")
# модель времени с накладными расходами заданий: медиана (время раннера − счёт), на сид — × заданий на сид
mkd = lambda s_: {"part": "cause", "seed": s_, "child": {"sec": 600.}, "child_nb": {"sec": 540.}, "refs": [{"arm": n, "sec": 240.} for n in ("LR90", "LR90nb")],
                  "arms": [{"arm": n, "sec": (1200. if n.startswith("L_int4") else 300.)} for n in
                           ("L_base_L1", "L_base_L2", "L_base_L3", "L_int1", "L_int3", "L_int3_dmg", "L_int3_up", "L_int4", "L_int4_rand", "L_int5", "L_int2")]}
mkl = lambda s_: {"part": "lifeA", "seed": s_, "child": {"sec": 600.}, "refs": [{"arm": "Rsize", "area": a, "sec": 240.} for a in (1, 2, 3)],
                  "chains": [{"arm": x, "sec": 300.} for x in ("a_freeze", "a_grow", "a_dup")], "noarea": []}
raw = [f(s_) for s_ in (1, 2, 3) for f in (mkd, mkl)]
for d in raw: d["sec"] = R.pool_run(R.job_phases(d)) * 60
jt = {f"{d['seed']}|{d['part']}": d["sec"] / 60 + o_ for d, o_ in zip(raw, (1., 4., 2., 2., 9., 1.))}  # медиана 2,0; среднее 3,17
tm = R.time_model(raw, job_times=jt); alt_ = np.mean([sum(R.pool_run(R.job_phases(d, te_fix=True, alt=True)) for d in raw if d["seed"] == s_) for s_ in (1, 2, 3)])
check("R28. модель времени: накладные расходы — медиана 2,0 мин; на сид +4,0 (два задания на сид); LR90alt в коде теста — с временем LR90",
      tm["overhead"]["median_min"] == 2. and tm["overhead"]["jobs_per_seed"] == 2. and close(tm["per_seed_min_with_overhead"]["as_is"], tm["per_seed_min"]["as_is"] + 4., .051)
      and close(tm["per_seed_min"]["te_fix_alt"], alt_, .051) and ("LR90alt", 4.) in R.job_phases(raw[0], alt=True)[0][1]
      and not any(x[0] == "LR90alt" for x in R.job_phases(raw[0])[0][1]), str(tm.get("overhead")))
dl = mkd(9); dl["refs"] = [{"arm": n, "sec": 1800.} for n in ("LR90", "LR90nb")]; dl["sec"] = R.pool_run(R.job_phases(dl)) * 60  # первая фаза занята: LR90alt удлиняет задание
tl = R.time_model([dl])["per_seed_min"]
check("R28б. модель времени: при занятой первой фазе код теста (с LR90alt) дольше; te_fix_alt — по фазам с LR90alt",
      tl["te_fix_alt"] > tl["te_fix"] and close(tl["te_fix_alt"], R.pool_run(R.job_phases(dl, te_fix=True, alt=True)), .051), str(tl))
# мощность (а) с исключением «у потолка» по своей ссылке Rsize: списки задач и среднее контраста FT
LF6 = []; L6 = []  # у Rsize области 1 задачи 16 и 19 — плато 1,0 и впятеро быстрее: у своей ссылки они у потолка, у R90 — нет
# задача 17 (вне FT по потолку R90, в мерах «всех») у своей ссылки медленная (τ 0,5): правило берёт задачи FT, а не «всех» — 17 не входит
for p_, d in zip(LF, Ld):
    old_ = np.asarray(next(r for r in d["refs"] if r["arm"] == "Rsize" and r["area"] == 1)["curve"])
    fast = np.stack([curve(CH[c], 1., REF[c][1] * .2 * seed_mul[d["seed"]]) if c in (16, 19) else
                     curve(CH[c], 1., .5 * seed_mul[d["seed"]]) if c == 17 else old_[:, j] for j, c in enumerate(A[1])], 1).tolist()
    d6 = dict(d, refs=[dict(r, curve=fast) if (r["arm"] == "Rsize" and r["area"] == 1) else r for r in d["refs"]]); L6.append(d6)
    q = os.path.join(tmp, f"lsz_{d['seed']}.json"); json.dump(d6, open(q, "w")); LF6.append(q)
po = R.read(LF6, CF)["power_own_ceiling"]["a_freeze"]; bad = []; diff_lists = False; diff_all = False
for a, codes in A.items():
    own = [j for j in excl[a][0] if np.mean([my_auc(np.asarray(next(r for r in d["refs"] if r["arm"] == "Rsize" and r["area"] == a)["curve"])[:, j]) for d in L6]) < .95]
    own_all = [j for j in excl[a][1] if np.mean([my_auc(np.asarray(next(r for r in d["refs"] if r["arm"] == "Rsize" and r["area"] == a)["curve"])[:, j]) for d in L6]) < .95]
    diff_lists |= own != excl[a][0]; diff_all |= own_all != own  # стенд различает «из FT» и «из всех»
    if po["in_FT"][str(a)] != [codes[j] for j in own]: bad.append(f"{a}: {po['in_FT'][str(a)]} / {[codes[j] for j in own]}")
    ao = np.array([area_my(next(x for x in d["chains"] if x["arm"] == "a_freeze")["areas"][a - 1]["curve"], own) for d in L6])
    ar = np.array([area_my(next(r for r in d["refs"] if r["arm"] == "Rsize" and r["area"] == a)["curve"], own) for d in L6])
    if not close(po["D_mean"][a - 1], (ao - 1.1 * ar + .1).mean()): bad.append(f"D{a}")
out6 = R.read(LF6, CF)
for j in (0, 1, 2):  # удержание — как в правиле (те же контрасты, что в retention)
    if not close(po["D_mean"][3 + j], out6["retention"][f"a_freeze|{j}"]["D"][0]): bad.append(f"R{j}")
check("R29. (а) с потолком по своей ссылке: задачи FT без тех, где AUC Rsize ≥ 0,95; контраст FT по ним (списки отличаются от списков по R90 и от «всех» без потолка)", not bad and diff_lists and diff_all, f"{bad}")
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if OK else 1)
