"""NUMERO-02: свои формулы и их перепроверка скрытыми цифрами.
Для цели t: округляем до S значащих цифр (t_r), окно [t_r − h, t_r + h], h — половина последнего разряда.
«Моя формула» — выражение из {π,e,φ,γ,δ} с наименьшим числом листьев (≤ 4), чьё значение в окне; при равенстве — ближайшее к t_r.
Успех — формула угадывает скрытые цифры: |f − t| < h/10. При H0 f ≈ равномерно в окне → p0 ≈ 0,1 (калибруется на случайных числах).
Режимы: select <allascii> <targets_test NUMERO-01> <out> | calib <out> | stub <out> | test <targets.json> <calib.json> <out>."""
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

def my_formula(V, t):
    tr, h = window(t)
    for L in (1, 2, 3, 4):
        a = V[L]; c = a[(a >= tr - h) & (a <= tr + h)]
        if c.size: f = float(c[np.argmin(np.abs(c - tr))]); return {"L": L, "f": f, "tr": tr, "h": h, "n_in_window": int(c.size)}
    return {"L": None, "f": None, "tr": tr, "h": h, "n_in_window": 0}

def judge(V, t):
    r = my_formula(V, t)
    r["success"] = bool(r["f"] is not None and abs(r["f"] - t) < r["h"] / 10)
    r["err_over_h"] = None if r["f"] is None else abs(r["f"] - t) / r["h"]
    return r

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
            if r["u_abs"] / t >= 0.1 * h / (10 * t): why = "u не мал против порога успеха"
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

def stub(out):
    V = build_levels(); res = {}
    for name, t in (("e_pi", math.e ** math.pi), ("pi_e", math.pi ** math.e), ("dg_phi", K["delta"] * K["gamma"] * K["phi"])):
        res[name] = judge(V, t)
    res["ok"] = all(res[k]["success"] for k in ("e_pi", "pi_e", "dg_phi"))
    json.dump(res, open(f"{out}/stub.json", "w"), indent=1); print(json.dumps(res)); return 0 if res["ok"] else 1

def test(targets, calib_path, out):
    V = build_levels(); C = json.load(open(calib_path)); T = json.load(open(targets))["kept"]; res = {"targets": {}}
    p0 = []
    for name, t in T.items():
        j = judge(V, t); j["zone"] = zone_of(t); j["p0"] = C[str(j["zone"])]["p_success"]; res["targets"][name] = j; p0.append(j["p0"])
    k = sum(j["success"] for j in res["targets"].values()); n = len(p0)
    # точный p по пуассон-биномиальному распределению: P(успехов ≥ k) при независимых p0_i
    dist = np.zeros(n + 1); dist[0] = 1.0
    for p in p0: dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p; dist[0] *= (1 - p)
    res.update(n=n, k=k, expected=float(sum(p0)), p_value=float(dist[k:].sum()))
    json.dump(res, open(f"{out}/test.json", "w"), indent=1); print(json.dumps({k_: res[k_] for k_ in ("n", "k", "expected", "p_value")}))

if __name__ == "__main__":
    m = sys.argv[1]
    if m == "select": select(sys.argv[2], sys.argv[3], sys.argv[4])
    elif m == "calib": calib(sys.argv[2])
    elif m == "stub": sys.exit(stub(sys.argv[2]))
    elif m == "test": test(sys.argv[2], sys.argv[3], sys.argv[4])
