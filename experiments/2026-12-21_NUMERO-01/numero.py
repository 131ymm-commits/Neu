"""NUMERO-01: попадают ли формулы из {pi, e, phi, gamma, delta} в физические константы точнее, чем в случайные числа.
Правда — от кода: полный перебор выражений до L листьев (без целых чисел), лучшая относительная ошибка для цели.
Запуск: python3 numero.py <режим pilot|test> <папка вывода>. Случайность — только в выборе случайных целей (сид в аргументах режима)."""
import json, math, sys, time
import numpy as np

K = {"pi": math.pi, "e": math.e, "phi": (1 + 5 ** 0.5) / 2, "gamma": 0.5772156649015329,
     "delta": 4.66920160910299}  # Фейгенбаум, 15 знаков (OEIS A006890)

def ops(x, y):
    """все 7 операций над всеми парами (внешнее произведение); возвращает плоский массив."""
    X, Y = np.meshgrid(x, y, indexing="ij"); X = X.ravel(); Y = Y.ravel()
    with np.errstate(all="ignore"):
        out = [X + Y, X - Y, X * Y, X / Y, np.power(X, Y), np.power(X, 1.0 / Y), np.log(Y) / np.log(X)]
    return np.concatenate(out)

def clean(v):
    v = v[np.isfinite(v) & (v > 0)]
    return np.unique(v)

def build(L):
    V = {1: np.array(list(K.values()))}
    if L >= 2: V[2] = clean(ops(V[1], V[1]))
    if L >= 3: V[3] = clean(np.concatenate([ops(V[2], V[1]), ops(V[1], V[2])]))
    if L >= 4: V[4] = clean(np.concatenate([ops(V[3], V[1]), ops(V[1], V[3]), ops(V[2], V[2])]))
    return np.unique(np.concatenate([V[k] for k in V]))

def best_err(S, t):
    i = np.searchsorted(S, t); c = S[max(i - 1, 0):i + 1]
    return float(np.min(np.abs(c - t) / t))

# Цели (CODATA 2022 / PDG 2024, по памяти; сверка второго способа — ворота). u — относительная неопределённость: ошибка ниже u не различима.
REAL = {"alpha_inv": (137.035999177, 1.6e-10), "mp_me": (1836.152673426, 1.7e-11), "mmu_me": (206.7682827, 2.2e-8),
        "mtau_me": (3477.23, 6.8e-5), "mn_mp": (1.00137841946, 4e-10), "sin2w": (0.23121, 1.7e-4),
        "alphas": (0.1180, 7.6e-3), "mH_mW": (125.20 / 80.3692, 1.5e-3)}
POS = {"e_pi": (math.e ** math.pi, 1e-12), "pi_e": (math.pi ** math.e, 1e-12), "dg_phi": (K["delta"] * K["gamma"] * K["phi"], 1e-12)}

def score(S, t, u): return max(best_err(S, t), u)

def run(mode, out, seed, L, nrand):
    t0 = time.time(); S = build(L); rng = np.random.default_rng(seed); res = {"mode": mode, "seed": seed, "L": L,
        "n_expr_values": int(S.size), "nrand": nrand, "build_s": round(time.time() - t0, 1), "targets": {}}
    for grp, T in (("real", REAL), ("pos", POS)):
        for name, (t, u) in T.items():
            s = score(S, t, u)
            # мутант: та же цель, сдвинутая на 1e-3 относительно (обязана потерять точность, если попадание неслучайно)
            r = np.exp(rng.uniform(np.log(t) - np.log(10) / 2, np.log(t) + np.log(10) / 2, nrand))
            sr = np.array([score(S, x, u) for x in r])
            p = float((np.sum(sr > s) + 0.5 * np.sum(sr == s)) / nrand)  # доля случайных, покрытых хуже
            res["targets"][name] = {"group": grp, "value": t, "u": u, "best_rel_err": s, "percentile": p,
                "rand_median_err": float(np.median(sr)), "mutant_err": score(S, t * (1 + 1e-3), u)}
    ps = [v["percentile"] for v in res["targets"].values() if v["group"] == "real"]
    res["mean_pct_real"] = float(np.mean(ps)); res["p_irwin_hall"] = irwin_hall_sf(sum(ps), len(ps))
    res["total_s"] = round(time.time() - t0, 1)
    json.dump(res, open(f"{out}/{mode}_L{L}_s{seed}.json", "w"), indent=1, ensure_ascii=False); print(json.dumps(res, ensure_ascii=False)[:3000])

def irwin_hall_sf(x, n):
    """P(сумма n равномерных >= x), точная формула."""
    cdf = sum((-1) ** k * math.comb(n, k) * (x - k) ** n for k in range(int(math.floor(x)) + 1)) / math.factorial(n)
    return 1 - cdf

if __name__ == "__main__":
    mode, out = sys.argv[1], sys.argv[2]
    seed, L, nrand = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    run(mode, out, seed, L, nrand)
