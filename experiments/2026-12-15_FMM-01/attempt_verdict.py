"""FMM-01, попытка: вердикт Т1–Т3 по json частей att_<ветвь>_<часть>.json и описательные строки.

Слова автора: «хм умножение больших матриц. давай пробовать». План — README, §6 «Попытка: план»; регистрация — PREREG-FMM-01.md.
Т1 C > A, Т2 B > A, Т3 D > E. Мера — доля прогонов с лучшим ≤ 47. Тест — односторонний точный тест Фишера (полный перебор
гипергеометрического хвоста), уровень ALPHA на тест; рядом — разность долей с интервалом Ньюкомба (по Уилсону, z = z_{1−α}):
нижний конец — односторонняя граница уровня α.
«Нет данных» по тесту — у одной из двух его ветвей: набор сидов не совпал с регистрацией, сид повторён, часть сухая или не той
ветви, у прогона ошибка, правда провалена или не ровно 10⁹ итераций.
Запуск: python3 attempt_verdict.py ПАПКА [ПАПКА …] [--out файл.json]; json частей ищутся в папках (без подпапок).
"""
import glob, json, math, os, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attempt as T  # noqa: E402

ALPHA = 0.005  # на тест — по заданию fmm_att_power; серия из трёх — не больше 0,015 (Бонферрони)
TARGET = 47
BUDGET = 10**9
TESTS = [("Т1", "C", "A"), ("Т2", "B", "A"), ("Т3", "D", "E")]


def lch(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def p_greater(x1, n1, x0, n0):
    """P(X1 ≥ x1) при краях (n1, n0; успехов x1 + x0) — односторонний p Фишера, полный перебор."""
    K, N = x1 + x0, n1 + n0
    d = lch(N, K)
    return min(1.0, sum(math.exp(lch(n1, k) + lch(n0, K - k) - d) for k in range(x1, min(K, n1) + 1)))


def wilson(k, n, z):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def newcombe(k1, n1, k0, n0, z):
    """Разность p1 − p0 и интервал Ньюкомба (гибридный, по Уилсону; Newcombe 1998, метод 10)."""
    p1, p0 = k1 / n1, k0 / n0
    l1, u1 = wilson(k1, n1, z); l0, u0 = wilson(k0, n0, z)
    d = p1 - p0
    return d, d - math.sqrt((p1 - l1) ** 2 + (u0 - p0) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p0 - l0) ** 2)


def load(dirs):
    docs = {}
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "att_*_*.json"))):
            docs[f] = json.load(open(f))
    return docs


def arm(branch, docs, n=None):
    """Прогоны ветви из всех её частей и причины «нет данных» (пустой список — данные годны)."""
    mine = [(f, d) for f, d in docs.items() if os.path.basename(f).startswith(f"att_{branch}_")]
    why, recs = [], []
    for f, d in mine:
        if d.get("dry") is not False:
            why.append(f"{os.path.basename(f)}: сухая часть")
        if d.get("branch") != branch:
            why.append(f"{os.path.basename(f)}: ветвь {d.get('branch')}")
        recs += d.get("records", [])
    seeds = [r.get("seed") for r in recs]
    if len(seeds) != len(set(seeds)):
        why.append("сид повторён")
    if sorted(set(seeds)) != T.seeds_all(branch, n):
        why.append("набор сидов не совпал с регистрацией")
    for r in recs:
        if "error" in r or r.get("truth") is not True or r.get("iters") != BUDGET or r.get("branch") != branch:
            why.append(f"прогон {r.get('seed')}: ошибка, правда, итерации или ветвь")
    return recs, why


def verdict(docs, alpha=None, n=None):
    alpha = ALPHA if alpha is None else alpha
    if alpha is None or not 0 < alpha < 0.5:
        raise ValueError("ALPHA не задан")
    z = statistics.NormalDist().inv_cdf(1 - alpha)
    arms = {b: arm(b, docs, n) for b in sorted(T.BASE)}
    out = {"alpha": alpha, "z": z, "target": TARGET, "arms": {}, "tests": [], "candidates": []}
    for b, (recs, why) in arms.items():
        best = [r["best"] for r in recs if "best" in r]
        out["arms"][b] = {"runs": len(recs), "le47": sum(x <= TARGET for x in best), "le48": sum(x <= 48 for x in best),
                          "median_best": statistics.median(best) if best else None, "min_best": min(best) if best else None,
                          "no_data": why}
        out["candidates"] += [{"branch": b, "seed": r["seed"], "best": r["best"]} for r in recs if r.get("best", 99) <= 46 and r.get("truth") is True]
    for name, x, y in TESTS:
        ax, ay = out["arms"][x], out["arms"][y]
        row = {"test": name, "arm": x, "base": y, "k_arm": ax["le47"], "n_arm": ax["runs"], "k_base": ay["le47"], "n_base": ay["runs"]}
        if ax["no_data"] or ay["no_data"] or not ax["runs"] or not ay["runs"]:
            row.update({"verdict": "нет данных", "p": None, "diff": None, "lo": None, "hi": None})
        else:
            p = p_greater(ax["le47"], ax["runs"], ay["le47"], ay["runs"])
            d, lo, hi = newcombe(ax["le47"], ax["runs"], ay["le47"], ay["runs"], z)
            row.update({"verdict": "подтверждено" if p <= alpha else "не подтверждено", "p": p, "diff": d, "lo": lo, "hi": hi})
        out["tests"].append(row)
    out["series_alpha_bonferroni"] = len(TESTS) * alpha
    return out


def main(argv):
    out = None
    if "--out" in argv:
        i = argv.index("--out"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    v = verdict(load(argv))
    for t in v["tests"]:
        ps = "—" if t["p"] is None else f"{t['p']:.3g}"
        ds = "—" if t["diff"] is None else f"{t['diff']:+.3f} [{t['lo']:+.3f}; {t['hi']:+.3f}]"
        print(f"{t['test']} {t['arm']} > {t['base']}: {t['k_arm']}/{t['n_arm']} против {t['k_base']}/{t['n_base']}, p = {ps}, разность {ds} → {t['verdict']}")
    for b, a in v["arms"].items():
        print(f"{b}: ≤ 47 {a['le47']}/{a['runs']}, ≤ 48 {a['le48']}/{a['runs']}, медиана лучшего {a['median_best']}, мин {a['min_best']}"
              + (f"; нет данных: {a['no_data'][:3]}" if a["no_data"] else ""))
    print("кандидаты ≤ 46:", v["candidates"] or "нет")
    if out:
        json.dump(v, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
