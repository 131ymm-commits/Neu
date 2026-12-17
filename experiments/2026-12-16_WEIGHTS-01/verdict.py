"""Вердикт WEIGHTS-01 по wdiary.json: законы З1–З6 (уровень под нулём задан кодом) и прогнозы П1–П6 (без уровня) для пары цепочки.

Пара выбирается по пути её второго снимка (конец учебного дня): python3 verdict.py WDIARY.json ПУТЬ_B [ПУТЬ_B2] [--out ФАЙЛ].
Два пути — тест и повтор: закон «держится в этой жизни», если прошёл в обоих днях. Без путей, с --all — каждая пара с тройкой
(сухой прогон на пилоте: сколько пар прошёл бы каждый критерий). Нет нужного числа в json — критерий не пройден («нет данных»).
"""
import json, math, sys

Z_H = 4.3          # З1: по Хёфдингу P(z ≥ 4,3) ≤ exp(−4,3²/2) ≈ 9,7e-5
ALPHA_H = 1e-4     # З3: по Хёфдингу P(agree − ½ ≥ t) ≤ exp(−2nt²); t = √(ln(1/α)/(2n)) даёт α = 1e-4
Z_N = 3.719        # З4, З5: нормальное приближение, Φ(−3,719) ≈ 1,0e-4
RANK_FRAC = 0.8    # З6: эффективный ранг ΔU_n не больше 0,8 меньшего из двух нулей той же формы — гаусса и перемешанных элементов ΔU_n
                   # (тяжёлые хвосты элементов снижают эффективный ранг и без структуры: t₃ при H 270 — 67,5 против 134,8 у гаусса)
MC_B = 199         # З2: выборок случайных знаков; «ни одна не выше» даёт p = 1/200
CORR = {"kid": (0.75, 1.10), "twin": (0.60, 0.88)}  # П1: коридор М1 в единицах lr·√(Δt·N) (у малыша — при lr 0,6457e-3)
RANK_MIN = 128     # П2: функциональный ранг выбора выше 128
W2 = ("kid", "twin")
ALPHA = {"З1": math.exp(-Z_H ** 2 / 2), "З2": 1 / (MC_B + 1), "З3": ALPHA_H, "З4": 1e-4, "З5": 1e-4, "З6": None}


def g(d, *ks):
    """d[k1][k2]… или None, если пути нет или значение None."""
    for k in ks:
        if not isinstance(d, (dict, list)): return None
        try: d = d[k]
        except (KeyError, IndexError, TypeError): return None
        if d is None: return None
    return d


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def items(o, k):
    """Критерии для пары k (снимки k → k + 1); тройка — k − 1 (сдвиги k − 1 → k и k → k + 1)."""
    P, T, SD, ST = o["pairs"][k], (o["triples"][k - 1] if k >= 1 and len(o["triples"]) > k - 1 else None), o["same_day"], o["start"]["rows"]
    out = {}

    def law(name, vals, ok):
        out[name] = {"values": vals, "pass": (None if any(v is None for v in vals.values()) else bool(ok(vals)))}

    if T is not None and g(T, "a") != k - 1: T = None
    law("З1", {w: num(g(T, w, "radial", "z_all")) for w in W2}, lambda v: all(v[w] >= Z_H for w in W2))
    law("З2", {**{w: num(g(P, w, "nulls", "m2", "mc_ge_S")) for w in W2}, **{w + "_B": num(g(P, w, "nulls", "m2", "mc_B")) for w in W2}},
        lambda v: all(v[w] == 0 and v[w + "_B"] == MC_B for w in W2))
    law("З3", {**{w: num(g(P, w, "nulls", "m4_bases", "sign_p", "agree")) for w in W2}, **{w + "_n": num(g(P, w, "nulls", "m4_bases", "sign_p", "n")) for w in W2}},
        lambda v: all(v[w + "_n"] > 0 and v[w] - .5 >= math.sqrt(math.log(1 / ALPHA_H) / (2 * v[w + "_n"])) for w in W2))
    law("З4", {"kid": num(g(P, "kid", "m6", "probe_F", "z_perm"))}, lambda v: v["kid"] <= -Z_N)
    law("З5", {"point": num(g(P, "m8_kid_minus_twin", "point")), "sd": num(g(P, "m8_kid_minus_twin", "sd"))}, lambda v: v["point"] - Z_N * v["sd"] > 0)
    law("З6", {**{w: num(g(P, w, "m3", "n", "delta", "eff_rank")) for w in W2}, **{w + "_gauss": num(g(P, w, "m3", "n", "gauss", "eff_rank")) for w in W2},
               **{w + "_shuf": num(g(P, w, "m3", "n", "shuffled", "eff_rank")) for w in W2}},
        lambda v: all(v[w] <= RANK_FRAC * min(v[w + "_gauss"], v[w + "_shuf"]) for w in W2))
    law("П1", {w: num(g(P, w, "nulls", "adam_units", "at_lr_lo", "all")) for w in W2}, lambda v: all(CORR[w][0] <= v[w] <= CORR[w][1] for w in W2))
    law("П2", {"kid": num(g(P, "kid", "m3f_task", "select", "func_rank"))}, lambda v: v["kid"] > RANK_MIN)
    law("П3", {"a": num(g(SD, k, "m10", "aligned_fixed")), "b": num(g(SD, k + 1, "m10", "aligned_fixed"))}, lambda v: v["b"] > v["a"])
    law("П4", {"kid": num(g(ST, k + 1, "excess", "kid"))}, lambda v: v["kid"] > 0)
    law("П5", {"kid": num(g(P, "kid", "nulls", "m4_bases", "sign_p_perp", "agree"))}, lambda v: v["kid"] > .5)
    law("П6", {w: num(g(P, w, "m6", "probe_F", "spearman_F_absD")) for w in W2}, lambda v: v["kid"] < v["twin"])
    for name, it in out.items():
        it["alpha"] = ALPHA.get(name); it["law"] = name.startswith("З")
    return out


def pair_index(o, path):
    idx = [i for i, c in enumerate(o["chain"]) if c["path"] == path]
    assert len(idx) == 1, f"снимок {path}: в цепочке {len(idx)} раз"
    k = idx[0] - 1; assert k >= 0 and o["pairs"][k]["a"] == k and o["pairs"][k]["b"] == k + 1, f"нет пары, кончающейся снимком {path}"
    return k


def main(argv):
    out_path = None
    if "--out" in argv: i = argv.index("--out"); out_path = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    o = json.load(open(argv[0], encoding="utf-8"))
    if argv[1:] == ["--all"]:
        ks = [k for k in range(len(o["pairs"])) if k >= 1]
    else:
        ks = [pair_index(o, p) for p in argv[1:]]; assert 1 <= len(ks) <= 2, "один путь — тест, два — тест и повтор"
    res = {"file": argv[0], "pairs": []}
    for k in ks:
        P = o["pairs"][k]
        res["pairs"].append({"k": k, "day_a": P["day_a"], "day_b": P["day_b"], "path_b": o["chain"][k + 1]["path"], "grows_in_pair": P.get("grows_in_pair"), "items": items(o, k)})
    names = list(res["pairs"][0]["items"])
    for pr in res["pairs"]:
        print(f"пара {pr['k']}: дни {pr['day_a']} → {pr['day_b']} ({pr['path_b']}), рост {pr['grows_in_pair']}")
        for n in names:
            it = pr["items"][n]; s = {True: "да", False: "нет", None: "нет данных"}[it["pass"]]
            print(f"  {n} {s:10} " + ", ".join(f"{a} {b:.6g}" if b is not None else f"{a} —" for a, b in it["values"].items()))
    if len(ks) == 2 and argv[1:] != ["--all"]:
        res["both"] = {n: all(pr["items"][n]["pass"] is True for pr in res["pairs"]) for n in names}
        print("тест и повтор: " + ", ".join(f"{n} {'держится' if v else 'нет'}" for n, v in res["both"].items()))
    if argv[1:] == ["--all"]:
        res["counts"] = {n: [sum(pr["items"][n]["pass"] is True for pr in res["pairs"]), len(res["pairs"])] for n in names}
        print("прошли (пар из пар с тройкой): " + ", ".join(f"{n} {a}/{b}" for n, (a, b) in res["counts"].items()))
    if out_path: json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
