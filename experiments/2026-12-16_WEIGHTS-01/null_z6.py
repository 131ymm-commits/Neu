"""WEIGHTS-01: уровень З6 — нуль перестановок на настоящих ΔU_n цепочки (только на раннере: веса в сессии не читаются).

Слова автора: «у нас есть результат. Веса. Есть матиматика. Формула или что то еще. Как меняются веса и как они соответствуют друг другу.»
З6 (verdict.py): eff_rank(ΔU_n) ≤ 0,8 · min(eff_rank гаусса, eff_rank перемешанной ΔU_n) — у малыша и близнеца.
Нуль H0: элементы ΔU_n взаимозаменяемы (структуры нет). Тогда сама ΔU_n и её перемешанная копия — две независимые выборки
одного распределения перестановок, и P(З6 пройден в день) ≤ P(e₁ ≤ 0,8 · e₂) для e₁, e₂ из этого распределения: минимум с гауссом
только снижает вероятность прохода. Оценка — по B перестановкам каждой ΔU_n: доля упорядоченных пар (i ≠ j) с e_i ≤ 0,8 · e_j.
eff_rank = ‖D‖_F⁴ / ‖DᵀD‖_F² (= (Σσ²)² / Σσ⁴, как wdiary.lowrank); совпадение с lowrank проверяется на каждой ΔU.
Запуск: python3 null_z6.py OUT.json B СНИМОК_1 … СНИМОК_n (те же снимки, что у wdiary.py).
"""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "kid"))
import wdiary as W  # noqa: E402

FRAC = 0.8


def eff(D):
    s2 = float((D * D).sum()); G = D.T @ D
    return s2 * s2 / float((G * G).sum())


def frac_pairs(e, frac=FRAC):
    """Доля упорядоченных пар i ≠ j с e_i ≤ frac · e_j (сортировка; полный перебор пар не нужен)."""
    e = np.sort(np.asarray(e, float)); B = len(e)
    # для каждого j — число i с e_i ≤ frac·e_j; при frac < 1 сам j туда не входит (e_j > frac·e_j при e_j > 0)
    cnt = np.searchsorted(e, frac * e, side="right").sum()
    return float(cnt) / (B * (B - 1))


def case(D, B, rng):
    obs = W.lowrank(D)["eff_rank"]
    assert abs(eff(D) - obs) <= 1e-9 * obs, (eff(D), obs)
    flat = D.ravel(); e = np.empty(B)
    for j in range(B):
        P = rng.permutation(flat).reshape(D.shape)
        e[j] = eff(P)
        if j < 3:
            r = W.lowrank(P)["eff_rank"]; assert abs(e[j] - r) <= 1e-9 * r, (e[j], r)
    return {"obs": obs, "B": B, "perm_mean": float(e.mean()), "perm_sd": float(e.std(ddof=1)), "perm_min": float(e.min()), "perm_max": float(e.max()),
            "min_over_max": float(e.min() / e.max()), "frac_pairs_le": frac_pairs(e), "obs_over_mean": float(obs / e.mean())}


def main(argv):
    out, B, paths = argv[0], int(argv[1]), argv[2:]
    S = [W.snap(p) for p in paths]; res = {"B": B, "frac": FRAC, "pairs": []}
    for i in range(len(S) - 1):
        A, Bs = S[i], S[i + 1]; IN, H = W.dims(A["kid"]["p"])
        row = {"a": i, "b": i + 1, "day_b": Bs["meta"].get("day"), "path_b": Bs["path"], "H": H}
        for wi, w in enumerate(("kid", "twin")):
            pa, pb = W.common(A[w]["p"], IN, H), W.common(Bs[w]["p"], IN, H)
            row[w] = case(pb["Un"] - pa["Un"], B, np.random.default_rng([2026121706, i, wi]))
        res["pairs"].append(row)
        print(f"пара {i}: день {row['day_b']}, H {H} | " + " | ".join(
            f"{w}: набл {row[w]['obs']:.2f}, перест. {row[w]['perm_mean']:.2f} ± {row[w]['perm_sd']:.3f} [{row[w]['perm_min']:.2f}; {row[w]['perm_max']:.2f}], "
            f"мин/макс {row[w]['min_over_max']:.4f}, доля пар ≤ 0,8 — {row[w]['frac_pairs_le']:.3g}" for w in ("kid", "twin")), flush=True)
    allc = [r[w] for r in res["pairs"] for w in ("kid", "twin")]
    res["max_frac_pairs_le"] = max(c["frac_pairs_le"] for c in allc)
    res["min_min_over_max"] = min(c["min_over_max"] for c in allc)
    res["alpha_day_rule"] = (1 / B) if res["max_frac_pairs_le"] == 0 and res["min_min_over_max"] > FRAC else None
    print(f"итог: наибольшая доля пар ≤ 0,8 — {res['max_frac_pairs_le']:.3g}; наименьшее мин/макс перестановок — {res['min_min_over_max']:.4f}; "
          f"уровень З6 на день по правилу (1/B, если ни одной пары и мин/макс > 0,8) — {res['alpha_day_rule']}")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
