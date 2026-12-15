"""LADDER-01, сводка пилота (план — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md, §3 и §6). Только по json заданий kid/ladder.py.
python3 kid/ladder_read.py --life L1.json ... --cause C1.json ... [--json out.json]   (--life: файлы life или пары lifeA + lifeB по сиду)
python3 kid/ladder_read.py --selftest — заглушки известного знака (трапеция с точкой 0, FT через контраст, исключения, удержание, мощность).
Пилот — не тест: здесь разброс, время, исключения по ссылке и разрыв; правило решения в тесте — по PREREG."""
import argparse, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t, tq

DELTA = .1; RET_THR = .9; CEIL = .95; FLOOR = .1; ALPHA = .025


def auc(y):
    """Трапеция на [0, бюджет] с точкой шага 0, нормированная на бюджет (сетка равномерная)."""
    y = np.asarray(y, float); return float(((y[1:] + y[:-1]) / 2).mean()) if len(y) > 1 else float(y[0])


def ft(ao, ar): return (ao - ar) / (1 - ar)


def kappa(y_o, y_r, fine=12001):
    """Растяжение времени κ: средняя кривой ссылки на [0, 1/κ] бюджета равна AUC ветви (ворота R90slow наоборот).
    κ > 1 — ветвь медленнее. Равномерное ускорение правила у ветви и ссылки κ не меняет (заглушка проверяющего, р2).
    Если ветвь не медленнее ссылки ни на каком префиксе — 1,0 (κ < 1 не оценивается: нужна кривая ссылки за бюджетом)."""
    y_r = np.asarray(y_r, float); a = auc(y_o); g = np.linspace(0, 1, fine); yr = np.interp(g, np.linspace(0, 1, len(y_r)), y_r)
    m = np.cumsum((yr[1:] + yr[:-1]) / 2) / (fine - 1) / g[1:]
    k = np.where(m >= a)[0]; return float(1 / g[1:][k[0]]) if len(k) else 1.
def slow_gate(r90, slow, k, idx):
    """Ворота R90slow-k: (got, exp) в AUC. exp — префикс R90 [0, бюджет/k]; got — каждая k-я точка замедленной кривой:
    та же сетка времени R90, что у префикса. По всем точкам сетки разные в k раз, и у вогнутой кривой ошибка трапеции
    даёт got − exp > 0 без всякого отклонения (заглушка проверяющего, р2: до +0,096 на 13 точках, до +0,002 на 121)."""
    r90 = np.asarray(r90, float); slow = np.asarray(slow, float)
    return area_auc(slow[::k], idx), area_auc(r90[: (len(r90) - 1) // k + 1], idx)
def d_ft(ao, ar, delta=DELTA): return ao - (1 + delta) * ar + delta          # > 0 ⟺ FT ≥ −δ
def d_ret(r, rjj, c, thr=RET_THR): return (r - c) - thr * (rjj - c)          # > 0 ⟺ доля прироста ≥ thr


def tail(y, q=.1):
    y = np.asarray(y, float); k = max(1, int(math.ceil(q * len(y)))); return float(y[-k:].mean())


def exclusions(ref_curves, chance):
    """ref_curves: список по сидам матриц [точка × задача] свежей ссылки R90; chance — угадывание по задаче.
    Возвращает (в FT, во всех мерах, таблица): AUC ≥ 0,95 — вне FT; прирост плато над угадыванием < 0,1 — вне всех мер."""
    A = np.array([[auc(np.asarray(c)[:, j]) for j in range(np.asarray(c).shape[1])] for c in ref_curves]).mean(0)
    Pl = np.array([[tail(np.asarray(c)[:, j]) for j in range(np.asarray(c).shape[1])] for c in ref_curves]).mean(0)
    keep_all = [j for j in range(len(A)) if Pl[j] - chance[j] >= FLOOR]
    keep_ft = [j for j in keep_all if A[j] < CEIL]
    return keep_ft, keep_all, [{"auc_ref": round(float(A[j]), 4), "plateau": round(float(Pl[j]), 4), "chance": round(chance[j], 4)} for j in range(len(A))]


def area_auc(curve, idx):
    c = np.asarray(curve, float); return float(np.mean([auc(c[:, j]) for j in idx])) if idx else float("nan")


def summary_ft(ao, ar):
    ao, ar = np.asarray(ao), np.asarray(ar); d = d_ft(ao, ar)
    return {"n": len(d), "auc_o": round(float(ao.mean()), 4), "auc_r": round(float(ar.mean()), 4), "FT": round(ft(ao.mean(), ar.mean()), 4),
            "D": paired_t(d), "D_sd": round(float(d.std(ddof=1)), 4) if len(d) > 1 else None}


def power_iu(mu, S, n, sims=4000, seed=0):
    """Доля моделированных опытов из n сидов, где все компоненты проходят односторонний t на уровне ALPHA (правило пересечения)."""
    r = np.random.default_rng(seed); mu = np.asarray(mu, float); k = len(mu)
    X = r.multivariate_normal(mu, np.asarray(S, float), size=(sims, n), method="svd")
    t = X.mean(1) / (X.std(1, ddof=1) / math.sqrt(n)); crit = tq(1 - ALPHA, n - 1); ok = t > crit
    return float(ok.all(1).mean()), [round(float(v), 3) for v in ok.mean(0)]


def choose_n(mu, S, lo=20, hi=60):
    for n in range(lo, hi + 1):
        p, one = power_iu(mu, S, n)
        if p >= .8: return n, p, one
    p, one = power_iu(mu, S, hi); return hi, p, one


def merge_life(ds):
    """Склейка «жизни» по сиду: lifeA (способ (а) и ссылки размера) + lifeB (base, (г), без области, ссылки R90) = один словарь, как у life.
    base — первой цепочкой (новизна читается по ней). Детство у половин может разойтись на разных процессорах (р2 № 16):
    отпечатки и процессоры — запись (child_fp_match, cpu), не остановка; парные сравнения — внутри одной половины."""
    out, half = [], {}
    for d in ds:
        if d.get("part", "life") == "life": out.append(d)
        else: half.setdefault(d["seed"], {})[d["part"]] = d
    for seed, h in sorted(half.items()):
        if set(h) != {"lifeA", "lifeB"}: raise ValueError(f"сид {seed}: есть только {sorted(h)} — нужна пара lifeA и lifeB")
        a, b = h["lifeA"], h["lifeB"]; m = dict(b)
        m.update(part="life", refs=b["refs"] + a["refs"], chains=b["chains"] + a["chains"], noarea=b["noarea"], sec=max(a["sec"], b["sec"]),
                 sec_parts={"lifeA": a["sec"], "lifeB": b["sec"]}, cpu={"lifeA": a.get("cpu"), "lifeB": b.get("cpu")},
                 child_fp_match=a["child"]["fp"] == b["child"]["fp"])
        out.append(m)
    return out


def read(life_files, cause_files):
    L = merge_life([json.load(open(f)) for f in life_files]); Cz = [json.load(open(f)) for f in cause_files]
    out = {"seeds_life": [d["seed"] for d in L], "seeds_cause": [d["seed"] for d in Cz]}
    if any("child_fp_match" in d for d in L): out["child_fp_match"] = {str(d["seed"]): d.get("child_fp_match") for d in L}
    d0 = (L or Cz)[0]; areas = {int(k): v for k, v in d0["areas"].items()}; ch = d0["chance"]; child = d0["child_tasks"]
    # исключения по R90 «жизни»
    meas = {a: (list(range(len(codes))), list(range(len(codes)))) for a, codes in areas.items()}  # без «жизни» — все задачи
    for a, codes in (areas.items() if L else []):
        refs = [next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"] for d in L]
        kf, ka, tab = exclusions(refs, [ch[str(c)] for c in codes]); meas[a] = (kf, ka)
        out.setdefault("exclusions", {})[str(a)] = {"in_FT": [codes[j] for j in kf], "in_all": [codes[j] for j in ka],
                                                     "tasks": {str(codes[j]): t for j, t in enumerate(tab)}}
    # новизна: точность base до уроков области минус угадывание
    for a, codes in areas.items():
        g = [[d["chains"][0]["areas"][a - 1]["ret_start"]["in"][str(c)][0] - ch[str(c)] for c in codes] for d in L if d["chains"][0]["arm"] == "base"]
        if g:
            g = np.array(g).mean(0); out.setdefault("novelty", {})[str(a)] = {"per_task": {str(c): round(float(v), 4) for c, v in zip(codes, g)}, "mean": round(float(g.mean()), 4),
                                                                              "replace": bool(g.mean() > .1)}
    # новизна замен (р2 № 13): точность base до уроков области на задачах её замены, в тот же миг, минус угадывание
    for a in areas:
        g = [[d["chains"][0]["areas"][a - 1]["repl_start"][c][0] - ch[c] for c in d["chains"][0]["areas"][a - 1]["repl_start"]]
             for d in L if d["chains"][0]["arm"] == "base" and "repl_start" in d["chains"][0]["areas"][a - 1]]
        if g:
            codes_r = list(L[0]["chains"][0]["areas"][a - 1]["repl_start"]); g = np.array(g).mean(0)
            out.setdefault("novelty_repl", {})[str(a)] = {"per_task": {c: round(float(v), 4) for c, v in zip(codes_r, g)}, "mean": round(float(g.mean()), 4)}
    # динамика (р2 № 14): средние кривые в точках 0, 1/12, 1/4, 1/2 и конец бюджета; наклон хвоста R90; детство на L3
    dyn = {}
    def pts(c, idx):
        c = np.asarray(c, float)[:, idx].mean(1) if idx else np.full(len(c), np.nan); n = len(c) - 1
        return [float(c[int(round(q * n))]) for q in (0, 1 / 12, 1 / 4, 1 / 2, 1)]
    for a in (areas if L else []):
        ka = meas[a][1]
        for d in L:
            for x in d["chains"]: dyn.setdefault(f"{x['arm']}|{a}", []).append(pts(x["areas"][a - 1]["curve"], ka))
            for r in d["refs"]:
                if r["area"] == a: dyn.setdefault(f"{r['arm']}|{a}", []).append(pts(r["curve"], ka))
    out["dynamics_points"] = {k: [round(float(v), 4) for v in np.mean(np.array(x), 0)] for k, x in dyn.items()}
    slope = {}
    for a in (areas if L else []):
        ka = meas[a][1]; sl = []
        for d in L:
            c = np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], float)
            y = c[:, ka].mean(1)[-13:] if ka else np.full(13, np.nan); sl.append(float(np.polyfit(np.arange(len(y)), y, 1)[0] * (len(y) - 1)))
        slope[str(a)] = paired_t(sl)  # прирост средней точности R90 за последние 13 замеров (≈ 10 % бюджета); плато — около 0
    out["R90_tail_gain"] = slope
    if L: out["child_L3_in"] = round(float(np.mean([np.mean([d["child"]["info"]["L3"]["ret"]["in"][str(c)][0] for c in child]) for d in L])), 4)
    def ref(d, kind, a): return next(r for r in d["refs"] if r["arm"] == kind and r["area"] == a)
    # FT ветвей «жизни» и ворота меры
    ftab = {}; Dvec = {}
    for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
        for a, codes in areas.items():
            kf = meas[a][0]; ao, ar = [], []
            for d in L:
                c = next(x for x in d["chains"] if x["arm"] == arm); ao.append(area_auc(c["areas"][a - 1]["curve"], kf))
                ar.append(area_auc(ref(d, "Rsize" if arm.startswith("a_") else "R90", a)["curve"], kf))
            ftab[f"{arm}|{a}"] = summary_ft(ao, ar); Dvec.setdefault(arm, {})[f"FT{a}"] = list(d_ft(np.array(ao), np.array(ar)))
    out["FT"] = ftab
    gates = {}
    for a in (areas if L else []):  # без файлов «жизни» ворот нет
        kf = meas[a][0]
        r90 = [area_auc(ref(d, "R90", a)["curve"], kf) for d in L]
        gates[f"neg|{a}"] = summary_ft([area_auc(ref(d, "R90alt", a)["curve"], kf) for d in L], r90)
        for k in (2, 4):
            ge = np.array([slow_gate(ref(d, "R90", a)["curve"], ref(d, f"R90slow{k}", a)["curve"], k, kf) for d in L]); got, exp = ge[:, 0], ge[:, 1]
            gates[f"slow{k}|{a}"] = {"FT_got": round(ft(got.mean(), np.mean(r90)), 4), "FT_exp": round(ft(exp.mean(), np.mean(r90)), 4),
                                     "dev_auc": paired_t(got - exp), "dev_sd": round(float((got - exp).std(ddof=1)), 4) if len(got) > 1 else None}
        pre = []
        for d in L:
            c = np.asarray(ref(d, "R90", a)["curve"]); p0 = max(1, int(round(.1 * (len(c) - 1))))
            pre.append((area_auc(c[p0:], kf), area_auc(c[: len(c) - p0], kf)))
        pre = np.array(pre); gates[f"pretrain_up|{a}"] = {"FT": round(ft(pre[:, 0].mean(), pre[:, 1].mean()), 4), "sign_ok": bool(ft(pre[:, 0].mean(), pre[:, 1].mean()) > 0)}
    if L and any(r["arm"] == "R90dmg" for r in L[0]["refs"]):
        gates["dmg_desc|1"] = summary_ft([area_auc(ref(d, "R90dmg", 1)["curve"], meas[1][0]) for d in L], [area_auc(ref(d, "R90", 1)["curve"], meas[1][0]) for d in L])
    out["gates"] = gates
    # удержание после области 3: детство, области 1, 2 (доля прироста над угадыванием)
    rtab = {}
    groups = {0: child, 1: [areas[1][j] for j in meas[1][1]], 2: [areas[2][j] for j in meas[2][1]]}
    for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
        for j, codes in groups.items():
            if not codes: continue
            cj = float(np.mean([ch[str(c)] for c in codes])); R, Rjj = [], []
            for d in L:
                cc = next(x for x in d["chains"] if x["arm"] == arm)
                end3 = cc["areas"][2]["ret_end"]["in"]; base = d["child"]["info"]["L3"]["ret"]["in"] if j == 0 else cc["areas"][j - 1]["ret_end"]["in"]
                R.append(np.mean([end3[str(c)][0] for c in codes])); Rjj.append(np.mean([base[str(c)][0] for c in codes]))
            R, Rjj = np.array(R), np.array(Rjj); dd = d_ret(R, Rjj, cj)
            rtab[f"{arm}|{j}"] = {"share": round(float((R.mean() - cj) / (Rjj.mean() - cj)), 4), "D": paired_t(dd), "D_sd": round(float(dd.std(ddof=1)), 4) if len(dd) > 1 else None}
            Dvec[arm][f"R{j}"] = list(dd); Dvec[arm][f"Rjj{j}"] = list(Rjj - cj)
    out["retention"] = rtab
    # цена (г) в удержании детства без новой области (описательно)
    if L and L[0].get("noarea"):
        cj = float(np.mean([ch[str(c)] for c in child])); sh = {}
        for arm in ("g_sp_noarea", "base_noarea"):
            v = [np.mean([next(x for x in d["noarea"] if x["arm"] == arm)["ret_end"]["in"][str(c)][0] for c in child]) for d in L]
            r0 = [np.mean([d["child"]["info"]["L3"]["ret"]["in"][str(c)][0] for c in child]) for d in L]
            sh[arm] = round(float((np.mean(v) - cj) / (np.mean(r0) - cj)), 4)
        out["noarea_share"] = sh
    # мощность правила для (а) и (г): FT = 0, доля удержания 0,95
    pw = {}
    for arm in ("a_freeze", "g_sp"):
        keys = [k for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec.get(arm, {})]
        if len(L) < 3 or not keys: continue
        M = np.array([Dvec[arm][k] for k in keys]).T
        if not np.isfinite(M).all(): pw[arm] = {"keys": keys, "note": "есть NaN (пустой список задач) — мощность не считается"}; continue
        S = np.cov(M, rowvar=False)
        mu = []
        for k in keys:
            if k.startswith("FT"): a = int(k[2]); mu.append(DELTA * (1 - ftab[f"{arm}|{a}"]["auc_r"]))
            else: mu.append(.05 * float(np.mean(Dvec[arm][f"Rjj{k[1]}"])))
        n, p, one = choose_n(mu, S); pw[arm] = {"keys": keys, "mu_alt": [round(v, 4) for v in mu], "sd": [round(float(v), 4) for v in np.sqrt(np.diag(S))], "n": n, "power": round(p, 3), "power_one": one}
    out["power"] = pw
    # причина: разрыв обучаемости и доли закрытия (описательно в пилоте)
    if Cz:
        kf = meas[1][0]
        def arm_auc(d, name): return area_auc(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], kf)
        def arm_logk(d, name, rname):
            c = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], float)
            r = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == rname)["curve"], float)
            return float(np.mean([math.log(kappa(c[:, j], r[:, j])) for j in kf]))
        LK = np.array([arm_logk(d, "L_base_L3", "LR90") for d in Cz]); out["gap_L3_logkappa"] = paired_t(LK)
        G = np.array([arm_auc(d, "LR90") - arm_auc(d, "L_base_L3") for d in Cz])
        lo = float(G.mean() - tq(.975, len(G) - 1) * G.std(ddof=1) / math.sqrt(len(G))) if len(G) > 1 else float("nan")
        out["gap_L3"] = {"G": paired_t(G), "lower_raw": lo, "no_gap": bool(not lo > 0)}
        out["gap_dose"] = {Lx: paired_t([arm_auc(d, "LR90") - arm_auc(d, f"L_base_{Lx}") for d in Cz]) for Lx in ("L1", "L2", "L3")}
        cl = {}
        for name, rname in (("L_int1", "LR90nb"), ("L_int2", "LR90nb"), ("L_int3", "LR90"), ("L_int3_dmg", "LR90"), ("L_int3_up", "LR90"),
                            ("L_int4", "LR90"), ("L_int4_rand", "LR90"), ("L_int5", "LR90")):
            Gi = np.array([arm_auc(d, rname) - arm_auc(d, name) for d in Cz])
            Ki = np.array([arm_logk(d, name, rname) for d in Cz])
            cl[name] = {"closure": round(float(1 - Gi.mean() / G.mean()), 4) if G.mean() else None, "D_half": paired_t(.5 * G - Gi),
                        "closure_kappa": round(float(1 - Ki.mean() / LK.mean()), 4) if LK.mean() else None, "D_half_kappa": paired_t(.5 * LK - Ki)}
        out["closure"] = cl
        pz = {}
        for d in Cz:
            for x in d["refs"][:1] + d["arms"]: pz.setdefault(x["arm"], []).append(auc(x["probe"]))
            pz.setdefault("child_nb_L3", []).append(auc(d["child_nb"]["probe"]))
        out["probe_auc"] = {k: round(float(np.mean(v)), 4) for k, v in pz.items()}
    # время
    out["time_min"] = {"life": [round(d["sec"] / 60, 1) for d in L], "cause": [round(d["sec"] / 60, 1) for d in Cz]}
    if any("sec_parts" in d for d in L): out["time_min"]["life_parts"] = [{k: round(v / 60, 1) for k, v in d["sec_parts"].items()} for d in L if "sec_parts" in d]
    out["cpu"] = sorted({str(c) for d in L + Cz for c in ((d.get("cpu") or {}).values() if isinstance(d.get("cpu"), dict) else [d.get("cpu")])})
    return out


def selftest():
    ok = True
    def chk(name, c, extra=""):
        nonlocal ok; ok &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
    chk("1. трапеция: [0, 1] → 0,5; постоянная 0,7 → 0,7", abs(auc([0, 1]) - .5) < 1e-12 and abs(auc([.7] * 9) - .7) < 1e-12)
    chk("1б. точка шага 0 входит: [0, 1, 1, 1, 1] → 0,875", abs(auc([0, 1, 1, 1, 1]) - .875) < 1e-12)
    r = np.random.default_rng(0); eq = True
    for _ in range(2000):
        ao, ar = r.uniform(.3, .95, 10), r.uniform(.3, .95, 10)
        eq &= (d_ft(ao, ar).mean() > 0) == (ft(ao.mean(), ar.mean()) > -DELTA)
    chk("2. контраст D > 0 ⟺ FT средних ≥ −δ (2000 случаев)", eq)
    t = np.linspace(0, 1, 121); y = lambda tt: 1 - np.exp(-tt / .15); ar = auc(y(t))
    chk("3. знак FT: медленнее < 0, так же = 0, быстрее > 0", ft(auc(y(t / 2)), ar) < 0 and abs(ft(auc(y(t)), ar)) < 1e-12 and ft(auc(y(2 * t)), ar) > 0)
    for k in (2, 4):  # префикс ссылки — сетка в k раз реже, чем у замедленной кривой: равенство до погрешности трапеции
        e = abs(auc(y(t)[: 120 // k + 1]) - auc(y(t / k))); chk(f"3б. ожидаемая AUC замедленной ×{k} по префиксу ссылки (до 10⁻³)", e < 1e-3, f"{e:.1e}")
    cur = np.stack([np.r_[np.linspace(.5, 1, 5), np.ones(116)], np.r_[np.linspace(.1, .15, 121)], np.r_[np.linspace(.1, .9, 61), np.full(60, .9)]], 1)
    kf, ka, tab = exclusions([cur, cur], [.5, .1, .1])
    chk("4. исключения: у потолка — вне FT, у пола — вне всего", kf == [2] and ka == [0, 2], str(tab))
    chk("5. удержание: доля 0,95 → D > 0, 0,85 → D < 0; на угадывании доля 0", d_ret(.1 + .95 * .8, .9, .1) > 0 and d_ret(.1 + .85 * .8, .9, .1) < 0 and abs((.1 - .1) / (.9 - .1)) < 1e-12)
    S = np.eye(3) * 1e-4; p_hi, _ = power_iu([.05] * 3, S, 20); p0, _ = power_iu([0.] * 3, S, 20)
    chk("6. мощность: большой эффект → ≈1, нулевой → ≤ α", p_hi > .99 and p0 <= ALPHA * 1.5, f"{p_hi:.3f}, {p0:.4f}")
    pa, _ = power_iu([.004] * 3, np.eye(3) * 1e-4, 20); pb, _ = power_iu([.004] * 3, np.eye(3) * 1e-4, 60)
    chk("6б. мощность растёт с n", pb > pa, f"{pa:.3f} → {pb:.3f}")
    c = np.asarray(y(t)); p0_ = 12
    chk("7. перенос вверх из кривой ссылки: FT > 0", ft(auc(c[p0_:]), auc(c[: 121 - p0_])) > 0)
    kb = kappa(y(t / 2), y(t)); kn = kappa(y(1.5 * t / 2), y(1.5 * t))
    chk("8. κ: ветвь вдвое медленнее → κ = 2 (±1 %); ускорение правила ×1,5 у обеих κ не меняет (доля закрытия по log κ ≈ 0)",
        abs(kb - 2) < .02 and abs(1 - math.log(kn) / math.log(kb)) < .03, f"{kb:.3f}, {kn:.3f}")
    dv = []
    for n_ in (13, 121):  # точное растяжение без шума: отклонение ворот 0 на сетке сухого прогона и пилота, и у быстрой задачи
        tt = np.linspace(0, 1, n_); yf = lambda x: .1 + .85 * (1 - np.exp(-x / .01))
        for k in (2, 4):
            g_, e_ = slow_gate(yf(tt)[:, None], yf(tt / k)[:, None], k, [0]); dv.append(abs(g_ - e_))
    chk("9. ворота R90slow: точное растяжение времени → got = exp (сетки совпадают), 13 и 121 точек, k = 2 и 4", max(dv) < 1e-12, f"{max(dv):.1e}")
    # 10. склейка lifeA + lifeB = life (р2 № 16): те же цепочки, ссылки, ветви без области; base первой; несовпадение детства — запись
    arms_a, arms_b = ["a_freeze", "a_grow", "a_dup"], ["base", "g_sp", "g_dmg"]
    mk = lambda part, arms, kinds, noar, fpv: {"part": part, "seed": 5, "sec": 60., "cpu": "X", "child": {"fp": {"L3": fpv}, "info": {}},
                                              "chains": [{"arm": x} for x in arms], "refs": [{"arm": k, "area": a} for a in (1, 2, 3) for k in kinds], "noarea": [{"arm": x} for x in noar]}
    A = mk("lifeA", arms_a, ["Rsize"], [], "f1"); Bd = mk("lifeB", arms_b, ["R90", "R90alt", "R90slow2", "R90slow4"], ["g_sp_noarea", "base_noarea"], "f1")
    m = merge_life([Bd, A])[0]; m2 = merge_life([A, dict(Bd, child={"fp": {"L3": "f2"}, "info": {}})])[0]
    good = (m["chains"][0]["arm"] == "base" and sorted(x["arm"] for x in m["chains"]) == sorted(arms_a + arms_b) and len(m["refs"]) == 15
            and len(m["noarea"]) == 2 and m["child_fp_match"] and not m2["child_fp_match"])
    try: merge_life([A]); lone = False
    except ValueError: lone = True
    chk("10. склейка lifeA + lifeB: все ветви и ссылки, base первой; разное детство — запись; одна половина — ошибка", good and lone)
    print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--life", nargs="*", default=[]); ap.add_argument("--cause", nargs="*", default=[])
    ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true"); a = ap.parse_args()
    if a.selftest: sys.exit(0 if selftest() else 1)
    res = read(a.life, a.cause)
    if a.json: json.dump(res, open(a.json, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
