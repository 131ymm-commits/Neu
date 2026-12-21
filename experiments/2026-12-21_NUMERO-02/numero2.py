"""NUMERO-02: свои формулы и их перепроверка скрытыми цифрами.
Для цели t: округляем до S значащих цифр (t_r), окно [t_r − h, t_r + h], h — половина последнего разряда.
«Моя формула» — выражение из {π,e,φ,γ,δ} с наименьшим числом листьев (≤ 4), чьё значение в окне; при равенстве — ближайшее к t_r.
Успех — формула угадывает скрытые цифры: |f − t| < h/10. Основной нуль (совет 96) — условный: при данном t_r скрытые цифры
равномерны в окне, p0_i = |[f−h/10, f+h/10] ∩ [t_r−h, t_r+h]| / 2h, без формулы — 0.
Режимы: gates <out> <allascii> <targets_fresh.json> | select <allascii> <targets_test NUMERO-01> <out> | calib <out> | stub <out> | test <targets.json> <calib.json> <out>."""
import json, math, sys
import numpy as np
sys.path.insert(0, "../2026-12-21_NUMERO-01")
from numero import K, ops, clean, rng_for, zone_of, ZONES, parse_allascii, SCOUT, CONVENTION

S_DIG = 5

def build_levels():
    V = {1: np.array(sorted(K.values()))}
    V[2] = clean(ops(V[1], V[1]))
    V[3] = clean(np.concatenate([ops(V[2], V[1]), ops(V[1], V[2])]))
    V[4] = clean(np.concatenate([ops(V[3], V[1]), ops(V[1], V[3]), ops(V[2], V[2])]))
    return V

def window(t):
    e = math.floor(math.log10(t)) - (S_DIG - 1); q = 10.0 ** e
    tr = round(t / q) * q; return tr, q / 2

def my_formula(V, t, leak=False):
    """leak=True — мутант утечки: среди формул окна выбирается ближайшая к истинному t, а не к t_r."""
    tr, h = window(t); ref = t if leak else tr
    for L in (1, 2, 3, 4):
        a = V[L]; c = a[(a >= tr - h) & (a <= tr + h)]
        if c.size: f = float(c[np.argmin(np.abs(c - ref))]); return {"L": L, "f": f, "tr": tr, "h": h, "n_in_window": int(c.size)}
    return {"L": None, "f": None, "tr": tr, "h": h, "n_in_window": 0}

def cond_p0(r):
    if r["f"] is None: return 0.0
    lo = max(r["f"] - r["h"] / 10, r["tr"] - r["h"]); hi = min(r["f"] + r["h"] / 10, r["tr"] + r["h"])
    return max(0.0, hi - lo) / (2 * r["h"])

def judge(V, t, leak=False):
    r = my_formula(V, t, leak)
    r["success"] = bool(r["f"] is not None and abs(r["f"] - t) < r["h"] / 10)
    r["err_over_h"] = None if r["f"] is None else abs(r["f"] - t) / r["h"]
    r["p0_cond"] = cond_p0(r)
    return r

def pb_tail(ps):
    d = np.zeros(len(ps) + 1); d[0] = 1.0
    for p in ps: d[1:] = d[1:] * (1 - p) + d[:-1] * p; d[0] *= (1 - p)
    return np.cumsum(d[::-1])[::-1]  # tail[k] = P(≥k)

def threshold(ps, alpha=0.05):
    tail = pb_tail(ps); k = next((k for k in range(len(ps) + 2) if k > len(ps) or tail[k] <= alpha), len(ps) + 1)
    return k, (float(tail[k]) if k <= len(ps) else 0.0)

LQ2 = sorted({math.log(a / b) for a in range(1, 5) for b in range(1, 5)})
def families(T, parents):
    """семейства: i и j родня, если ln t_i = c1·ln t_j + c2·ln b + ln(p/q), |c| ≤ 2, b — 0 или величина из parents ∪ T; точность 1e-7."""
    names = list(T); L = {n: math.log(T[n]) for n in names}; B = [0.0] + [math.log(v) for v in parents] + list(L.values())
    fam = {n: n for n in names}
    def root(n):
        while fam[n] != n: n = fam[n]
        return n
    for i, a in enumerate(names):
        for b in names[:i]:
            hit = any(abs(L[a] - c1 * L[b] - c2 * lb - lq) < 1e-7 * max(1, abs(L[a]))
                      for c1 in (-2, -1, 1, 2) for c2 in (-2, -1, 0, 1, 2) for lb in B for lq in LQ2)
            if hit: fam[root(a)] = root(b)
    groups = {}
    for n in names: groups.setdefault(root(n), []).append(n)
    return list(groups.values())

def select(allascii, seen_json, out):
    """свежие цели: безразмерные строки CODATA, ни разу не считавшиеся в NUMERO-01 и не почти-дубли (|Δ|ln|| < 3e-3) посчитанных и друг друга."""
    seen = [math.log(v) for v in SCOUT.values()] + [math.log(c["value"]) for c in json.load(open(seen_json))["kept"]]
    rows = sorted(parse_allascii(allascii), key=lambda r: (abs(r["u_abs"] / r["value"]) if r["value"] else 1, r["name"]))
    kept, log = {}, []
    for r in rows:
        t = abs(r["value"]); why = None
        if r["unit"] or r["u_abs"] == 0: why = "единица или точное"
        elif not (1e-3 <= t <= 1e4): why = "вне 1e-3..1e4"
        elif abs(t - 1) < 0.01: why = "|t−1| < 1 %"
        elif any(w in r["name"] for w in CONVENTION): why = "соглашение"
        else:
            tr, h = window(t)
            if r["u_abs"] / t >= 0.1 * h / (10 * t): why = "u ≥ 10 % порога успеха h/10"
            elif any(abs(abs(math.log(t)) - abs(b)) < 3e-3 for b in seen): why = "почти-дубль посчитанной или оставленной"
        if why: log.append((r["name"], why)); continue
        kept[r["name"]] = t; seen.append(math.log(t))
    json.dump({"kept": kept, "dropped": log}, open(out, "w"), indent=1, ensure_ascii=False)
    print(f"оставлено {len(kept)}"); [print("  +", k) for k in kept]

def calib(out, n_per_zone=2000):
    V = build_levels(); res = {}
    for z, (a, b) in enumerate(ZONES):
        y = 10 ** rng_for(f"n2-pseudo-{z}").uniform(a, b, n_per_zone)
        js = [judge(V, x) for x in y]
        res[z] = {"n": n_per_zone, "p_success": float(np.mean([j["success"] for j in js])),
                  "p_no_formula": float(np.mean([j["f"] is None for j in js])),
                  "L_hist": {str(L): int(sum(j["L"] == L for j in js)) for L in (1, 2, 3, 4, None)}}
    json.dump(res, open(f"{out}/calib.json", "w"), indent=1); print(json.dumps(res))

def gates(out, allascii, targets_json, n=4000):
    """ворота совета 96, без настоящих целей теста: равномерность скрытых цифр, мутанты, мощность."""
    V = build_levels(); res = {}
    rg = rng_for("n2-gates"); y = 10 ** rg.uniform(-3, 4, n); y = y[np.abs(y - 1) >= 0.01]
    js = [judge(V, x) for x in y]
    res["uniform_check"] = {"n": len(js), "sum_p0_cond": float(sum(j["p0_cond"] for j in js)), "successes": int(sum(j["success"] for j in js))}
    jl = [judge(V, x, leak=True) for x in y]
    res["mutant_leak"] = {"successes": int(sum(j["success"] for j in jl)), "sum_p0_cond": float(sum(j["p0_cond"] for j in jl))}
    T = json.load(open(targets_json))["kept"]; tset = {round(math.log(v), 9) for v in T.values()}
    rows = [r for r in parse_allascii(allascii) if not r["unit"] and r["u_abs"] and 1e-3 <= abs(r["value"]) <= 1e4
            and round(math.log(abs(r["value"])), 9) not in tset and r["u_abs"] / abs(r["value"]) < 1e-8]
    fr = [(abs(r["value"]) - window(abs(r["value"]))[0]) / (2 * window(abs(r["value"]))[1]) + 0.5 for r in rows]
    res["hidden_digit_position_nontest"] = {"n": len(fr), "hist10": np.histogram(fr, bins=10, range=(0, 1))[0].tolist()}
    sh = {}
    for name, t in (("e_pi", math.e ** math.pi), ("pi_e", math.pi ** math.e), ("dg_phi", K["delta"] * K["gamma"] * K["phi"])):
        tr, h = window(t); sh[name] = judge(V, t + 0.6 * h)["success"]
    res["mutant_shift_success"] = sh
    pw = []
    for L in (3, 4):
        vals = V[L][(V[L] > 1e-3) & (V[L] < 1e4) & (np.abs(V[L] - 1) >= 0.01)]
        for v in vals[rng_for(f"n2-power-{L}").integers(0, vals.size, 200)]:
            j = judge(V, float(v)); pw.append({"L": L, "success": j["success"], "own_won": j["f"] == float(v)})
    res["power_grammar_targets"] = {str(L): {"n": 200, "success_rate": float(np.mean([p["success"] for p in pw if p["L"] == L])),
                                            "foreign_formula_won": float(np.mean([not p["own_won"] for p in pw if p["L"] == L]))} for L in (3, 4)}
    parents = list(SCOUT.values()) + [c["value"] for c in json.load(open("../../gha_out/numero01_test/targets_test.json"))["kept"]]
    res["families"] = families(T, parents)
    json.dump(res, open(f"{out}/gates.json", "w"), indent=1, ensure_ascii=False); print(json.dumps(res, ensure_ascii=False)[:3000])

def stub(out):
    V = build_levels(); res = {}
    for name, t in (("e_pi", math.e ** math.pi), ("pi_e", math.pi ** math.e), ("dg_phi", K["delta"] * K["gamma"] * K["phi"])):
        res[name] = judge(V, t)
    res["ok"] = all(res[k]["success"] for k in ("e_pi", "pi_e", "dg_phi"))
    json.dump(res, open(f"{out}/stub.json", "w"), indent=1); print(json.dumps(res)); return 0 if res["ok"] else 1

def test(targets, calib_path, gates_path, out):
    V = build_levels(); C = json.load(open(calib_path)); T = json.load(open(targets))["kept"]; res = {"targets": {}}
    G = json.load(open(gates_path))["families"]; reps = [g[0] for g in G]  # представитель — первый по порядку targets_fresh.json
    for name, t in T.items():
        j = judge(V, t); j["zone"] = zone_of(t); j["p0_zone"] = C[str(j["zone"])]["p_success"]; j["rep"] = name in reps; res["targets"][name] = j
    for tag, names in (("primary_reps", reps), ("secondary_all", list(T))):
        ps = [res["targets"][n]["p0_cond"] for n in names]; k = sum(res["targets"][n]["success"] for n in names)
        kc, lvl = threshold(ps); tail = pb_tail(ps)
        res[tag] = {"n": len(names), "k": int(k), "expected": float(sum(ps)), "k_threshold": kc, "actual_level": lvl,
                    "p_value": float(tail[k]) if k <= len(ps) else 0.0, "H1": bool(k >= kc)}
    json.dump(res, open(f"{out}/test.json", "w"), indent=1); print(json.dumps({k_: res[k_] for k_ in ("primary_reps", "secondary_all")}))

if __name__ == "__main__":
    m = sys.argv[1]
    if m == "select": select(sys.argv[2], sys.argv[3], sys.argv[4])
    elif m == "calib": calib(sys.argv[2])
    elif m == "stub": sys.exit(stub(sys.argv[2]))
    elif m == "gates": gates(sys.argv[2], sys.argv[3], sys.argv[4])
    elif m == "test": test(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
