"""Проверяющий, LADDER-01 р3 (этап «пилот», по итогам пилота). Независимый пересчёт pilot_sum.json из сырого вывода 30 заданий.
Не импортирует kid/ladder_read.py и kid/tstat.py: своя трапеция (np.trapezoid по сетке), свой квантиль t (неполная бета-функция,
цепная дробь), свой наклон (наименьшие квадраты через lstsq), свой κ (точное пересечение средней кусочно-линейной кривой, без сетки).
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 recompute_r3.py <корень репозитория> <out.json>"""
import json, math, sys
import numpy as np

ROOT = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else None
SEEDS = list(range(900, 910))
def load(seed, part): return json.load(open(f"{ROOT}/gha_out/ladder_p{seed}_{part}/{part}.json", encoding="utf-8"))


# ---------- статистика (своя)
def betacf(a, b, x, it=300, eps=1e-15):
    tiny = 1e-300; qab, qap, qam = a + b, a + 1, a - 1; c, d = 1., 1 - qab * x / qap
    d = tiny if abs(d) < tiny else d; d = 1 / d; h = d
    for m in range(1, it + 1):
        m2 = 2 * m; aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = tiny if abs(d) < tiny else d; c = 1 + aa / c; c = tiny if abs(c) < tiny else c; d = 1 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = tiny if abs(d) < tiny else d; c = 1 + aa / c; c = tiny if abs(c) < tiny else c; d = 1 / d; de = d * c; h *= de
        if abs(de - 1) < eps: break
    return h
def ibeta(a, b, x):
    if x <= 0: return 0.
    if x >= 1: return 1.
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2): return math.exp(lb) * betacf(a, b, x) / a
    return 1 - math.exp(lb) * betacf(b, a, 1 - x) / b
def t_cdf(t, df):
    x = df / (df + t * t); p = .5 * ibeta(df / 2, .5, x); return 1 - p if t > 0 else p
def t_q(p, df):
    lo, hi = -50., 50.
    for _ in range(200):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2
assert abs(t_q(.975, 9) - 2.262157) < 1e-5 and abs(t_q(.975, 19) - 2.093024) < 1e-5 and abs(t_q(.975, 59) - 2.000995) < 1e-5
def ci(d, p=.975):
    d = np.asarray(d, float); n = len(d); m = d.mean(); h = t_q(p, n - 1) * d.std(ddof=1) / math.sqrt(n); return [m, m - h, m + h]


# ---------- меры (свои)
def auc(y):
    y = np.asarray(y, float); return float(np.trapezoid(y, np.linspace(0, 1, len(y))))
def area_auc(curve, idx): c = np.asarray(curve, float); return float(np.mean([auc(c[:, j]) for j in idx]))
def run_mean_cross(yr, a):
    """Наименьшее g ∈ (0, 1], где (1/g)∫₀^g y_r = a, y_r кусочно-линейная на равномерной сетке. Нет — None."""
    yr = np.asarray(yr, float); n = len(yr) - 1; h = 1 / n; I = 0.
    if yr[0] >= a: return 0.
    for i in range(n):
        y0, y1 = yr[i], yr[i + 1]; s = (y1 - y0) / h; g0 = i * h
        # F(u) = I + y0 u + s u²/2 − a (g0 + u) = 0, u ∈ (0, h]
        A_, B_, C_ = s / 2, y0 - a, I - a * g0
        roots = []
        if abs(A_) < 1e-15:
            if abs(B_) > 1e-15: roots = [-C_ / B_]
        else:
            disc = B_ * B_ - 4 * A_ * C_
            if disc >= 0:
                q = math.sqrt(disc); roots = [(-B_ - q) / (2 * A_), (-B_ + q) / (2 * A_)]
        roots = sorted(u for u in roots if 1e-15 < u <= h + 1e-15)
        if roots: return g0 + roots[0]
        I += (y0 + y1) / 2 * h
    return None
def logk(yo, yr, trunc=True):
    g = run_mean_cross(yr, auc(yo))
    if g is None: return 0. if trunc else None
    return -math.log(max(g, 1 / 12000))   # нижняя граница g — как сетка автора (12001 точка)


R = {"life": {}, "cause": {}}
for s in SEEDS:
    a, b, c = load(s, "lifeA"), load(s, "lifeB"), load(s, "cause"); R["life"][s] = (a, b); R["cause"][s] = c
b0 = R["life"][900][1]; AREAS = {int(k): v for k, v in b0["areas"].items()}; CH = b0["chance"]; CHILD = b0["child_tasks"]
out = {}

# ---------- исключения: средняя по сидам AUC и плато (последние ⌈0,1·121⌉ = 13 точек) R90 «жизни»
EXC = {}
for ar, codes in AREAS.items():
    cur = [np.asarray(next(r for r in R["life"][s][1]["refs"] if r["arm"] == "R90" and r["area"] == ar)["curve"]) for s in SEEDS]
    A = np.mean([[auc(cc[:, j]) for j in range(len(codes))] for cc in cur], 0)
    P = np.mean([[cc[-13:, j].mean() for j in range(len(codes))] for cc in cur], 0)
    keep_all = [j for j in range(len(codes)) if P[j] - CH[str(codes[j])] >= .1]; keep_ft = [j for j in keep_all if A[j] < .95]
    EXC[ar] = (keep_ft, keep_all)
    out.setdefault("exclusions", {})[str(ar)] = {"in_FT": [codes[j] for j in keep_ft], "in_all": [codes[j] for j in keep_all],
                                                 "tasks": {str(codes[j]): {"auc_ref": A[j], "plateau": P[j], "chance": CH[str(codes[j])]} for j in range(len(codes))}}

# ---------- новизна
for ar, codes in AREAS.items():
    g = np.mean([[next(x for x in R["life"][s][1]["chains"] if x["arm"] == "base")["areas"][ar - 1]["ret_start"]["in"][str(cd)][0] - CH[str(cd)] for cd in codes] for s in SEEDS], 0)
    out.setdefault("novelty", {})[str(ar)] = {"mean": float(g.mean()), "replace": bool(g.mean() > .1)}

# ---------- динамика: средние по сидам и задачам in_all, точки 0, 10, 30, 60, 120
def chain(s, arm):
    a, b = R["life"][s]
    return next(x for x in a["chains"] + b["chains"] if x["arm"] == arm)
def ref(s, arm, ar):
    a, b = R["life"][s]
    return next(x for x in a["refs"] + b["refs"] if x["arm"] == arm and x["area"] == ar)
dyn = {}
for ar in AREAS:
    ka = EXC[ar][1]
    for s in SEEDS:
        a, b = R["life"][s]
        for x in b["chains"] + a["chains"]:
            c_ = np.asarray(x["areas"][ar - 1]["curve"])[:, ka].mean(1); dyn.setdefault(f"{x['arm']}|{ar}", []).append(c_[[0, 10, 30, 60, 120]])
        for r in b["refs"] + a["refs"]:
            if r["area"] == ar: c_ = np.asarray(r["curve"])[:, ka].mean(1); dyn.setdefault(f"{r['arm']}|{ar}", []).append(c_[[0, 10, 30, 60, 120]])
out["dynamics_points"] = {k: list(np.mean(v, 0)) for k, v in dyn.items()}

# ---------- хвост R90: наклон МНК по последним 13 точкам × 12
tg = {}
for ar in AREAS:
    sl = []
    for s in SEEDS:
        y = np.asarray(ref(s, "R90", ar)["curve"])[:, EXC[ar][1]].mean(1)[-13:]; X = np.c_[np.ones(13), np.arange(13)]
        sl.append(np.linalg.lstsq(X, y, rcond=None)[0][1] * 12)
    tg[str(ar)] = ci(sl)
out["R90_tail_gain"] = tg
out["child_L3_in"] = float(np.mean([np.mean([R["life"][s][1]["child"]["info"]["L3"]["ret"]["in"][str(cd)][0] for cd in CHILD]) for s in SEEDS]))

# ---------- FT и D
def dft(ao, ar_, dl=.1): return np.asarray(ao) - (1 + dl) * np.asarray(ar_) + dl
FT, DV = {}, {}
for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
    for ar in AREAS:
        kf = EXC[ar][0]; ao = np.array([area_auc(chain(s, arm)["areas"][ar - 1]["curve"], kf) for s in SEEDS])
        rr = np.array([area_auc(ref(s, "Rsize" if arm.startswith("a_") else "R90", ar)["curve"], kf) for s in SEEDS])
        FT[f"{arm}|{ar}"] = {"auc_o": ao.mean(), "auc_r": rr.mean(), "FT": (ao.mean() - rr.mean()) / (1 - rr.mean()), "D": ci(dft(ao, rr)), "D_sd": dft(ao, rr).std(ddof=1)}
        DV.setdefault(arm, {})[f"FT{ar}"] = dft(ao, rr)
out["FT"] = FT

# ---------- ворота
G = {}
for ar in AREAS:
    kf = EXC[ar][0]; r90 = np.array([area_auc(ref(s, "R90", ar)["curve"], kf) for s in SEEDS])
    alt = np.array([area_auc(ref(s, "R90alt", ar)["curve"], kf) for s in SEEDS])
    G[f"neg|{ar}"] = {"FT": (alt.mean() - r90.mean()) / (1 - r90.mean()), "D": ci(dft(alt, r90)), "D_sd": dft(alt, r90).std(ddof=1)}
    for k in (2, 4):
        got = np.array([area_auc(np.asarray(ref(s, f"R90slow{k}", ar)["curve"])[::k], kf) for s in SEEDS])
        exp = np.array([area_auc(np.asarray(ref(s, "R90", ar)["curve"])[: 120 // k + 1], kf) for s in SEEDS])
        G[f"slow{k}|{ar}"] = {"FT_got": (got.mean() - r90.mean()) / (1 - r90.mean()), "FT_exp": (exp.mean() - r90.mean()) / (1 - r90.mean()), "dev_auc": ci(got - exp), "dev_sd": (got - exp).std(ddof=1)}
    pu = np.array([(area_auc(np.asarray(ref(s, "R90", ar)["curve"])[12:], kf), area_auc(np.asarray(ref(s, "R90", ar)["curve"])[:109], kf)) for s in SEEDS])
    f_ = (pu[:, 0].mean() - pu[:, 1].mean()) / (1 - pu[:, 1].mean()); G[f"pretrain_up|{ar}"] = {"FT": f_, "sign_ok": bool(f_ > 0)}
kf = EXC[1][0]; dm = np.array([area_auc(ref(s, "R90dmg", 1)["curve"], kf) for s in SEEDS]); r90 = np.array([area_auc(ref(s, "R90", 1)["curve"], kf) for s in SEEDS])
G["dmg_desc|1"] = {"FT": (dm.mean() - r90.mean()) / (1 - r90.mean()), "D": ci(dft(dm, r90))}
out["gates"] = G

# ---------- удержание после области 3: детство (L3 своей половины и чужой), области 1, 2
RT = {}
groups = {0: CHILD, 1: [AREAS[1][j] for j in EXC[1][1]], 2: [AREAS[2][j] for j in EXC[2][1]]}
for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
    for j, codes in groups.items():
        cj = float(np.mean([CH[str(cd)] for cd in codes])); Rv, Rjj, Rjj_own = [], [], []
        for s in SEEDS:
            a, b = R["life"][s]; x = chain(s, arm); end3 = x["areas"][2]["ret_end"]["in"]
            own = a if arm.startswith("a_") else b
            bj = b["child"]["info"]["L3"]["ret"]["in"] if j == 0 else x["areas"][j - 1]["ret_end"]["in"]
            bo = own["child"]["info"]["L3"]["ret"]["in"] if j == 0 else x["areas"][j - 1]["ret_end"]["in"]
            Rv.append(np.mean([end3[str(cd)][0] for cd in codes])); Rjj.append(np.mean([bj[str(cd)][0] for cd in codes])); Rjj_own.append(np.mean([bo[str(cd)][0] for cd in codes]))
        Rv, Rjj, Rjj_own = map(np.array, (Rv, Rjj, Rjj_own)); dd = (Rv - cj) - .9 * (Rjj - cj); dd_own = (Rv - cj) - .9 * (Rjj_own - cj)
        RT[f"{arm}|{j}"] = {"share": (Rv.mean() - cj) / (Rjj.mean() - cj), "D": ci(dd), "D_sd": dd.std(ddof=1), "D_own_half": ci(dd_own), "max_abs_diff_Rjj_own": float(np.abs(Rjj - Rjj_own).max())}
        DV[arm][f"R{j}"] = dd; DV[arm][f"Rjj{j}"] = Rjj - cj
out["retention"] = RT

# ---------- причина: G, log κ (точное пересечение), доза—ответ, доли закрытия
kf = EXC[1][0]
def carm(s, name): c = R["cause"][s]; return next(x for x in c["refs"] + c["arms"] if x["arm"] == name)
def cauc(s, name): return area_auc(carm(s, name)["curve"], kf)
def clogk(s, name, rname, trunc=True):
    co, cr = np.asarray(carm(s, name)["curve"]), np.asarray(carm(s, rname)["curve"]); v = [logk(co[:, j], cr[:, j], trunc) for j in kf]
    return v
Gv = np.array([cauc(s, "LR90") - cauc(s, "L_base_L3") for s in SEEDS]); LK = np.array([np.mean(clogk(s, "L_base_L3", "LR90")) for s in SEEDS])
out["gap_L3"] = {"G": ci(Gv), "no_gap": bool(not ci(Gv)[1] > 0)}; out["gap_L3_logkappa"] = ci(LK)
out["gap_dose"] = {L: ci([cauc(s, "LR90") - cauc(s, f"L_base_{L}") for s in SEEDS]) for L in ("L1", "L2", "L3")}
cl = {}
for name, rname in (("L_int1", "LR90nb"), ("L_int2", "LR90nb"), ("L_int3", "LR90"), ("L_int3_dmg", "LR90"), ("L_int3_up", "LR90"), ("L_int4", "LR90"), ("L_int4_rand", "LR90"), ("L_int5", "LR90")):
    Gi = np.array([cauc(s, rname) - cauc(s, name) for s in SEEDS]); Ki = np.array([np.mean(clogk(s, name, rname)) for s in SEEDS])
    cl[name] = {"closure": 1 - Gi.mean() / Gv.mean(), "D_half": ci(.5 * Gv - Gi), "closure_kappa": 1 - Ki.mean() / LK.mean(), "D_half_kappa": ci(.5 * LK - Ki)}
out["closure"] = cl
pz = {}
for s in SEEDS:
    c = R["cause"][s]
    for x in c["refs"][:1] + c["arms"]: pz.setdefault(x["arm"], []).append(auc(x["probe"]))
    pz.setdefault("child_nb_L3", []).append(auc(c["child_nb"]["probe"]))
out["probe_auc"] = {k: float(np.mean(v)) for k, v in pz.items()}
out["time_min"] = {"lifeA": [R["life"][s][0]["sec"] / 60 for s in SEEDS], "lifeB": [R["life"][s][1]["sec"] / 60 for s in SEEDS], "cause": [R["cause"][s]["sec"] / 60 for s in SEEDS]}
out["per_seed_min_mean"] = float(np.mean([R["life"][s][0]["sec"] / 60 + R["life"][s][1]["sec"] / 60 + R["cause"][s]["sec"] / 60 for s in SEEDS]))

def conv(o):
    if isinstance(o, dict): return {k: conv(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)): return [conv(v) for v in o]
    if isinstance(o, (np.floating, float)): return float(o)
    if isinstance(o, (np.integer,)): return int(o)
    return o
out = conv(out)
if OUT: json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)

# ---------- сверка с pilot_sum.json по ключам
S = json.load(open(f"{ROOT}/gha_out/ladder_pilot_sum/pilot_sum.json", encoding="utf-8"))
bad, n = [], 0
def cmp(path, mine, theirs, tol):
    global n
    if isinstance(theirs, dict):
        for k in theirs:
            if isinstance(mine, dict) and k in mine: cmp(path + "/" + k, mine[k], theirs[k], tol)
    elif isinstance(theirs, list) and theirs and not isinstance(theirs[0], (dict, list)):
        if isinstance(mine, list) and len(mine) == len(theirs):
            for i, (u, v) in enumerate(zip(mine, theirs)): cmp(f"{path}[{i}]", u, v, tol)
        else: bad.append((path, mine, theirs))
    elif isinstance(theirs, bool) or isinstance(theirs, str) or theirs is None:
        n += 1
        if mine != theirs: bad.append((path, mine, theirs))
    elif isinstance(theirs, (int, float)):
        n += 1
        if not (isinstance(mine, (int, float)) and abs(mine - theirs) <= tol(path)): bad.append((path, mine, theirs))
def tol(path): return 2e-3 if "kappa" in path or "closure" in path else 6e-5
for key in ("exclusions", "novelty", "dynamics_points", "R90_tail_gain", "child_L3_in", "FT", "gates", "retention", "gap_L3", "gap_L3_logkappa", "gap_dose", "closure", "probe_auc"):
    cmp(key, out.get(key), S[key], tol)
print(f"сверено чисел: {n}; расхождений: {len(bad)}")
for b_ in bad[:60]: print("  ", b_)
