"""Мощность повтора SOCIAL-01 по разбросу первой волны (сиды 0–11). Числа для PREREG — из лога задания на раннере:
gha_par/ksoc01_power.sh — первая редакция (4 гипотезы, α = 0,05/4); gha_par/ksoc01_power2.sh — после проверки по трём линзам (5 гипотез, разбивка по задачам).
python3 kid/social_power.py <папки первой волны ...> [--json out]   |   python3 kid/social_power.py --selftest
1. Основные гипотезы: парные разности по сидам первой волны (точность, средняя по 8 задачам), их среднее и ст. откл. (ddof 1); мощность повтора
   на 12 сидах — доля из 200 000 нормальных наборов (оценка Монте-Карло), где односторонняя граница t-интервала (α = 0,05/5, Бонферрони на 5 гипотез)
   проходит порог, при истинной разности = наименьший интересный эффект (НИЭ) и ст. откл. первой волны; плюс та же мощность при разности первой волны.
2. Разбивка по задачам (H1 — длины 1–7, H1b — 10 цифр): разность первой волны по каждой задаче с 95-процентным парным t и мощность события
   «нижняя граница 95-процентного парного t > 0» на 12 сидах при разности и ст. откл. первой волны (оценка Монте-Карло).
3. К H2 (вред ложной речи): talk10 с речью чужого примера на проверке (in_shuf) − cut10, 95-процентный парный t."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq, paired_t
import social_read as sr

ALPHA = 0.05 / 5  # пять основных гипотез (H1, H1b, H2, H3, H4), общий ложный уровень серии ≤ 0,05
N = 12
# имя, (ветвь x, ключ x), (ветвь y, ключ y), направление (+1: x − y > порог; −1: x − y < порог), порог, НИЭ
HYP = [
    ("H1 синергия: talk10 − cut10 (длины 1–7)", ("talk10", "in"), ("cut10", "in"), +1, 0.10, 0.15),
    ("H1b синергия: talk10 − cut10 (10 цифр)", ("talk10", "ood"), ("cut10", "ood"), +1, 0.10, 0.15),
    ("H2 опора на смысл: talk10 − он же с речью чужого примера", ("talk10", "in"), ("talk10", "in_shuf"), +1, 0.10, 0.15),
    ("H3 неспецифичность: shuffle10 − cut10", ("shuffle10", "in"), ("cut10", "in"), -1, 0.02, 0.0),
    ("H4 цена уровня: solo − talk10", ("solo", "in"), ("talk10", "in"), +1, 0.10, 0.15),
]


def power(mu, sd, n, sign, thr, reps=200000, seed=0, alpha=ALPHA):
    """Доля наборов, где односторонняя граница (точка ∓ t(1 − α; n − 1)·sd/√n) проходит порог в нужную сторону."""
    r = np.random.default_rng(seed); x = r.normal(mu, sd, (reps, n)); m = x.mean(1); h = tq(1 - alpha, n - 1) * x.std(1, ddof=1) / np.sqrt(n)
    return float(((m - h) > thr).mean()) if sign > 0 else float(((m + h) < thr).mean())


def common(runs, x, y): return sorted(set(sr.seeds_of(runs, x[0])) & set(sr.seeds_of(runs, y[0])))
def diffs(runs, x, y): c = common(runs, x, y); return sr.last(runs, x[0], x[1], c) - sr.last(runs, y[0], y[1], c)
def task_diffs(runs, x, y):
    """Матрица сиды × задачи: разность x − y по каждой задаче в последней точке."""
    c = common(runs, x, y); M = lambda a, k: np.array([runs[a][s]["curve"][-1][k] for s in c], float)
    return M(x[0], x[1]) - M(y[0], y[1])


def main(paths, jout=None):
    runs = sr.load(paths); out = {"alpha_each": ALPHA, "n": N, "t_quantile": tq(1 - ALPHA, N - 1), "hyp": {}, "по задачам": {}}
    print(f"1. α на гипотезу {ALPHA:.4f} (одностороннее), t({1 - ALPHA:.4f}; {N - 1}) = {out['t_quantile']:.4f}; оценка Монте-Карло, 200 000 наборов")
    for name, x, y, sign, thr, sie in HYP:
        d = diffs(runs, x, y); mu, sd = float(d.mean()), float(d.std(ddof=1))
        p_sie, p_obs = power(sie, sd, N, sign, thr), power(mu, sd, N, sign, thr)
        out["hyp"][name] = {"wave1_mean": mu, "wave1_sd": sd, "n_wave1": int(len(d)), "threshold": thr, "sie": sie, "power_at_sie": p_sie, "power_at_wave1": p_obs}
        print(f"  {name}: первая волна {mu:+.4f}, ст. откл. {sd:.4f} (сидов {len(d)}); порог {thr:+.2f}, НИЭ {sie:+.2f}; мощность при НИЭ {p_sie:.6f}, при разности первой волны {p_obs:.6f}")
    names = runs["talk10"][sr.seeds_of(runs, "talk10")[0]]["tasks"]
    print("2. Разбивка по задачам (первая волна): разность, 95 % парный t; мощность «нижняя 95 % граница > 0» на 12 сидах при разности первой волны")
    for hid, x, y in (("H1", ("talk10", "in"), ("cut10", "in")), ("H1b", ("talk10", "ood"), ("cut10", "ood"))):
        D = task_diffs(runs, x, y); rows = {}
        for k, nm in enumerate(names):
            mu, sd = float(D[:, k].mean()), float(D[:, k].std(ddof=1))
            rows[nm] = {"t95": paired_t(D[:, k]), "sd": sd, "power_lower95_gt0": power(mu, sd, N, +1, 0.0, alpha=.025) if sd > 0 else float(mu > 0)}
            print(f"  {hid} {nm}: {rows[nm]['t95']}, ст. откл. {sd:.4f}; мощность {rows[nm]['power_lower95_gt0']:.4f}")
        cnt = sum(v["t95"][1] > 0 for v in rows.values())
        print(f"  {hid}: задач с нижней 95 % границей > 0 в первой волне — {cnt} из {len(names)}")
        out["по задачам"][hid] = {"tasks": rows, "count_lower95_gt0": cnt}
    d = diffs(runs, ("talk10", "in_shuf"), ("cut10", "in")); out["talk10 in_shuf − cut10 in"] = {"t95": paired_t(d), "n": int(len(d))}
    print(f"3. К H2: talk10 с речью чужого примера на проверке − cut10 (длины 1–7): {paired_t(d)} (95 % парный t, сидов {len(d)})")
    if jout: json.dump(out, open(jout, "w"), ensure_ascii=False, indent=1)
    return out


def selftest():
    """Знаки и уровни: при истинной разности на пороге мощность ≈ α; далеко за порогом — ≈ 1; для H3 — зеркально; α = 0,025 для разбивки."""
    ok = True
    for sign, thr, mu, want, al in ((+1, .1, .1, "≈α", ALPHA), (+1, .1, .3, "≈1", ALPHA), (-1, .02, .02, "≈α", ALPHA), (-1, .02, -.05, "≈1", ALPHA),
                                    (+1, .1, 0., "≈0", ALPHA), (+1, 0., 0., "≈α", .025)):
        p = power(mu, .02, N, sign, thr, reps=100000, alpha=al)
        good = abs(p - al) < .004 if want == "≈α" else (p > .999 if want == "≈1" else p < 1e-4)
        ok &= good; print(("OK  " if good else "ПРОВАЛ ") + f"знак {sign:+d}, порог {thr}, истинная {mu}, α {al}: мощность {p:.4f} ({want})")
    ok &= abs(tq(1 - ALPHA, N - 1) - 2.718079) < 1e-5; print(f"t(0,99; 11) = {tq(1 - ALPHA, N - 1):.6f} (по таблице 2,718079)")
    print("ИТОГ selftest:", "OK" if ok else "ПРОВАЛ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    a = sys.argv[1:]; j = None
    if "--json" in a: i = a.index("--json"); j = a[i + 1]; a = a[:i] + a[i + 2:]
    main(a, j)
