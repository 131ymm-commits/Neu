"""NUMERO-01: попадают ли формулы из {pi, e, phi, gamma, delta} в физические константы точнее, чем в случайные числа.
Правда — от кода: полный перебор выражений до L листьев (без целых чисел), лучшая относительная ошибка для цели.
Редакция 2 (совет 95, 21.12.2026): механический отбор целей теста (select), калибровка нуля на псевдоцелях (calib),
отдельный rng на цель (сид = хеш имени), заглушки (stub), тест (test).
Режимы:
  python3 numero.py select <allascii.txt> <out.json>   — набор теста по правилам PREREG (без счёта покрытия)
  python3 numero.py calib  <out_dir>                    — калибровка нуля, мощность, плотность окон ±1 %; цели теста не трогает
  python3 numero.py stub   <out_dir>                    — заглушки: u-пол, положительные контроли
  python3 numero.py test   <targets.json> <calib_pools.json> <out_dir> — тест (только после регистрации)
"""
import hashlib, itertools, json, math, sys, time
import numpy as np

K = {"pi": math.pi, "e": math.e, "phi": (1 + 5 ** 0.5) / 2, "gamma": 0.5772156649015329,
     "delta": 4.66920160910299}  # Фейгенбаум, 15 знаков (OEIS A006890)
L_MAIN, N_RAND, HALF_DEC = 4, 10000, 0.5

# ---------- грамматика ----------
def ops(x, y):
    """7 операций над всеми парами. Отрицательные и нулевые значения отбрасываются после каждого шага (свойство грамматики)."""
    X, Y = np.meshgrid(x, y, indexing="ij"); X = X.ravel(); Y = Y.ravel()
    with np.errstate(all="ignore"):
        out = [X + Y, X - Y, X * Y, X / Y, np.power(X, Y), np.power(X, 1.0 / Y), np.log(Y) / np.log(X)]
    return np.concatenate(out)

def clean(v):
    return np.unique(v[np.isfinite(v) & (v > 0)])

def build(L=L_MAIN):
    V = {1: np.array(sorted(K.values()))}
    if L >= 2: V[2] = clean(ops(V[1], V[1]))
    if L >= 3: V[3] = clean(np.concatenate([ops(V[2], V[1]), ops(V[1], V[2])]))
    if L >= 4: V[4] = clean(np.concatenate([ops(V[3], V[1]), ops(V[1], V[3]), ops(V[2], V[2])]))
    return np.unique(np.concatenate([V[k] for k in V]))

def best_err(S, t):
    """лучшая относительная ошибка для массива целей t (векторно)."""
    t = np.atleast_1d(np.asarray(t, float)); i = np.searchsorted(S, t)
    lo = S[np.clip(i - 1, 0, S.size - 1)]; hi = S[np.clip(i, 0, S.size - 1)]
    return np.minimum(np.abs(lo - t), np.abs(hi - t)) / t

def rng_for(name):
    return np.random.default_rng(int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], "little"))

def percentile(S, name, t, u, n=N_RAND):
    """p_t: доля случайных целей своего окна (±0,5 декады, логравномерно, тот же u), покрытых хуже; ничьи пополам."""
    r = np.exp(rng_for(name).uniform(math.log(t) - HALF_DEC * math.log(10), math.log(t) + HALF_DEC * math.log(10), n))
    s = max(float(best_err(S, t)[0]), u); sr = np.maximum(best_err(S, r), u)
    return {"best_rel_err": s, "percentile": float((np.sum(sr > s) + 0.5 * np.sum(sr == s)) / n),
            "rand_median_err": float(np.median(sr)), "ratio_to_rand_median": s / float(np.median(sr))}

def irwin_hall_sf(x, n):
    cdf = sum((-1) ** k * math.comb(n, k) * (x - k) ** n for k in range(int(math.floor(x)) + 1)) / math.factorial(n)
    return 1 - cdf

# ---------- отбор целей теста (правила PREREG ред. 2) ----------
SCOUT = {"alpha_inv": 137.035999177, "mp_me": 1836.152673426, "mmu_me": 206.7682827, "mtau_me": 3477.23,
         "mn_mp": 1.00137841946, "sin2w": 0.23121, "alphas": 0.1180, "mH_mW": 125.20 / 80.3692}
U_MAX, NEAR_ONE, COUPLE_DLN, REL_TOL, CMAX = 1e-6, 0.01, 3e-3, 1e-7, 2
LQ = sorted({math.log(a / b) for a in range(1, 5) for b in range(1, 5)})  # малые рациональные множители p/q, p,q ≤ 4
CONVENTION = ("relative atomic mass", "Sackur-Tetrode")
ALG_LINKS = {"muon mag. mom. anomaly": "alpha_inv (a_μ ≈ α/2π)", "muon g factor": "alpha_inv (g/2-1 ≈ α/2π)",
             "electron g factor": "alpha_inv (g/2-1 ≈ α/2π)", "electron mag. mom. anomaly": "alpha_inv",
             "fine-structure constant": "alpha_inv", "inverse fine-structure constant": "alpha_inv"}

def parse_allascii(path):
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        if len(line) < 110 or line.startswith(("Quantity", "---", " ")): continue
        name = line[:60].strip(); unit = line[110:].strip()
        vs = line[60:85].replace(" ", "").replace("...", ""); us = line[85:110].replace(" ", "")
        try: v = float(vs)
        except ValueError: continue
        u = 0.0 if us.startswith("(exact") else float(us)
        rows.append({"name": name, "value": v, "u_abs": u, "unit": unit})
    return rows

def select(path, out):
    rows = parse_allascii(path); log = []; cand = []
    for r in rows:
        why = None; t = abs(r["value"])
        if r["unit"]: why = "есть единица"
        elif r["u_abs"] == 0: why = "точное значение"
        elif r["u_abs"] / t >= U_MAX: why = "u ≥ 1e-6"
        elif abs(t - 1) < NEAR_ONE: why = "|t−1| < 1 %"
        elif not (1e-3 <= t <= 1e4): why = "вне диапазона калибровки 1e-3..1e4"
        elif any(w in r["name"] for w in CONVENTION): why = "зависит от соглашения (шкала 12C, 1 K и давление)"
        elif r["name"] in ALG_LINKS: why = "алгебраическая связь: " + ALG_LINKS[r["name"]]
        if why: log.append((r["name"], why)); continue
        cand.append(dict(r, t=t, u_rel=r["u_abs"] / t))
    # мультипликативная зависимость: ln t_k = Σ c_i ln b_i + ln(p/q), |c| ≤ CMAX, p,q ≤ 4, не больше 2 опорных; база растёт в порядке возрастания u.
    base = [("SCOUT:" + k, math.log(v)) for k, v in SCOUT.items()]; kept = []
    for c in sorted(cand, key=lambda c: (c["u_rel"], c["name"])):
        lt = math.log(c["t"]); dep = None
        for (nb, lb) in base:
            if abs(abs(lt) - abs(lb)) < COUPLE_DLN: dep = f"сцепка с {nb} (|Δln| < {COUPLE_DLN})"; break
        if not dep:
            for (n1, l1), (n2, l2) in itertools.combinations(base, 2):
                for c1, c2 in itertools.product(range(-CMAX, CMAX + 1), repeat=2):
                    if (c1 or c2) and any(abs(lt - c1 * l1 - c2 * l2 - lq) < max(REL_TOL * abs(lt), 1e-9) for lq in LQ):
                        dep = f"ln t = {c1}·ln {n1} + {c2}·ln {n2}"; break
                if dep: break
            if not dep:
                for (n1, l1) in base:
                    for c1 in range(-CMAX, CMAX + 1):
                        if c1 and any(abs(lt - c1 * l1 - lq) < max(REL_TOL * abs(lt), 1e-9) for lq in LQ): dep = f"ln t = {c1}·ln {n1}"; break
                    if dep: break
        base.append((c["name"], lt))
        if dep: log.append((c["name"], dep)); continue
        kept.append({"name": c["name"], "value": c["t"], "u_rel": c["u_rel"]})
    json.dump({"rules": {"U_MAX": U_MAX, "NEAR_ONE": NEAR_ONE, "COUPLE_DLN": COUPLE_DLN, "REL_TOL": REL_TOL, "CMAX": CMAX},
               "kept": kept, "dropped": log}, open(out, "w"), indent=1, ensure_ascii=False)
    print(f"оставлено {len(kept)}, отброшено {len(log)}")
    for k in kept: print("  +", k["name"])

# ---------- калибровка нуля, мощность, плотность (без целей теста) ----------
ZONES = [(-3, -1), (-1, -0.0043), (0.0043, 1), (1, 2), (2, 3), (3, 4)]  # декады log10; |y−1| < 1 % исключено
ZONES += [(math.log10(k * 0.99), math.log10(k * 1.01)) for k in (2, 3, 4)]  # ±1 % около 2, 3, 4 (цели теста m_d/m_p, m_h/m_p, m_α/m_p)

def zone_of(t):
    """зона цели: сначала ±1 % у 2, 3, 4, иначе декадная."""
    for z in range(6, 9):
        a, b = ZONES[z]
        if a <= math.log10(t) <= b: return z
    lt = math.log10(t)
    return next(z for z in range(6) if ZONES[z][0] <= lt <= ZONES[z][1])

def calib(out, n_per_zone=600, n_rand=N_RAND):
    t0 = time.time(); S = build(); res = {"n_expr_values": int(S.size), "zones": {}}
    allp = []
    for z, (a, b) in enumerate(ZONES):
        rg = rng_for(f"pseudo-zone-{z}"); y = 10 ** rg.uniform(a, b, n_per_zone)
        ps = np.array([percentile(S, f"pseudo-{z}-{i}", yi, 1e-12, n_rand)["percentile"] for i, yi in enumerate(y)])
        allp.append(ps)
        ks = ks_uniform(ps); frac = float(np.mean(ps < 0.05))
        w = [int(np.sum(np.abs(S - yi) <= 0.01 * yi)) for yi in y[:50]]
        res["zones"][f"{a}..{b}"] = {"n": int(ps.size), "mean_p": float(ps.mean()), "frac_p_lt_0.05": frac,
            "frac_p_gt_0.95": float(np.mean(ps > 0.95)), "ks_p": ks, "S_in_pm1pct_median": float(np.median(w))}
    json.dump({str(z): p.tolist() for z, p in enumerate(allp)}, open(f"{out}/calib_pools.json", "w"))
    P = np.concatenate(allp[:6]); res["all"] = {"n": int(P.size), "mean_p": float(P.mean()), "ks_p": ks_uniform(P)}
    # нуль суммы n целей: эмпирически (наборы из псевдоцелей) против Ирвина — Холла
    rg = rng_for("null-sum"); res["null_sum"] = {}
    for n in (4, 6, 8, 10, 12):
        sums = P[rg.integers(0, P.size, (10000, n))].sum(1); thr = float(np.quantile(sums, 0.95))
        res["null_sum"][n] = {"emp_q95": thr, "IH_sf_at_emp_q95": irwin_hall_sf(thr, n)}
        # мощность: p ~ Beta(a,1), среднее m = a/(a+1)
        res["null_sum"][n]["power"] = {str(m): float(np.mean(rg.beta(m / (1 - m), 1, (10000, n)).sum(1) > thr))
                                       for m in (0.55, 0.6, 0.66, 0.75)}
    res["total_s"] = round(time.time() - t0, 1)
    json.dump(res, open(f"{out}/calib.json", "w"), indent=1, ensure_ascii=False); print(json.dumps(res, ensure_ascii=False)[:4000])

def ks_uniform(p):
    p = np.sort(p); n = p.size; d = max(np.max(np.arange(1, n + 1) / n - p), np.max(p - np.arange(n) / n))
    lam = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * d
    return float(min(1, 2 * sum((-1) ** (k - 1) * math.exp(-2 * k * k * lam * lam) for k in range(1, 101))))

# ---------- заглушки ----------
def stub(out):
    S = build(); res = {}
    for name, t in (("e_pi", math.e ** math.pi), ("pi_e", math.pi ** math.e), ("dg_phi", K["delta"] * K["gamma"] * K["phi"])):
        res[name] = percentile(S, name, t, 1e-12, 2000)
    res["u_floor"] = percentile(S, "u_floor", 137.0, 0.5, 2000)  # u ≫ шага сетки → p ровно 0,5
    ok = all(res[k]["percentile"] == 1.0 for k in ("e_pi", "pi_e", "dg_phi")) and res["u_floor"]["percentile"] == 0.5
    # подставные цели: значение грамматики со сдвигом ~1e-9 должны обнаруживаться (p ≥ 0,95) в ≥ 80 % случаев
    rg = rng_for("plant"); pl = S[(S > 1e-3) & (S < 1e4)]; pv = pl[rg.integers(0, pl.size, 200)] * (1 + rg.normal(0, 1e-9, 200))
    det = np.mean([percentile(S, f"plant-{i}", v, 1e-9, 2000)["percentile"] >= 0.95 for i, v in enumerate(pv)])
    res["planted_detect_rate"] = float(det); ok = ok and det >= 0.8
    res["ok"] = bool(ok); json.dump(res, open(f"{out}/stub.json", "w"), indent=1); print(json.dumps(res)); return 0 if ok else 1

# ---------- тест ----------
def test(targets, pools_path, out):
    S = build(); T = json.load(open(targets))["kept"]; res = {"n_expr_values": int(S.size), "targets": {}}
    for c in T:
        res["targets"][c["name"]] = dict(percentile(S, c["name"], c["value"], c["u_rel"]), value=c["value"], u=c["u_rel"])
    ps = [v["percentile"] for v in res["targets"].values()]; res["n"] = len(ps); res["sum_p"] = float(sum(ps))
    res["p_irwin_hall"] = irwin_hall_sf(sum(ps), len(ps))
    # первичный p: стратифицированный эмпирический нуль — для каждой цели p из пула псевдоцелей её зоны (calib_pools.json)
    pools = json.load(open(pools_path)); rg = rng_for("test-null"); null = np.zeros(100000)
    for c in T:
        pool = np.array(pools[str(zone_of(c["value"]))]); res["targets"][c["name"]]["zone"] = zone_of(c["value"])
        null += pool[rg.integers(0, pool.size, null.size)]
    res["p_empirical"] = float((np.sum(null >= res["sum_p"]) + 1) / (null.size + 1))
    json.dump(res, open(f"{out}/test.json", "w"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    m = sys.argv[1]
    if m == "select": select(sys.argv[2], sys.argv[3])
    elif m == "calib": calib(sys.argv[2])
    elif m == "stub": sys.exit(stub(sys.argv[2]))
    elif m == "test": test(sys.argv[2], sys.argv[3], sys.argv[4])
