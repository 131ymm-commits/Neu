"""Мощность повтора SOCIAL-01 по разбросу первой волны (сиды 0–11). Числа для PREREG — из лога задания на раннере (gha_par/ksoc01_power.sh).
python3 kid/social_power.py <папки первой волны ...> [--json out]   |   python3 kid/social_power.py --selftest
Для каждой основной гипотезы: парные разности по сидам первой волны, их среднее и ст. откл. (ddof 1); мощность повтора на n сидах —
доля из 200 000 нормальных наборов (оценка Монте-Карло), где односторонняя граница t-интервала (α = 0,05/4, Бонферрони на 4 гипотезы) проходит порог,
при истинной разности = наименьший интересный эффект (НИЭ) и ст. откл. первой волны. Плюс та же мощность при разности первой волны."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq
import social_read as sr

ALPHA = 0.05 / 4  # четыре основные гипотезы, общий ложный уровень серии ≤ 0,05
N = 12
# имя, (ветвь x, ключ x), (ветвь y, ключ y), направление (+1: x − y > порог; −1: x − y < порог), порог, НИЭ
HYP = [
    ("H1 синергия: talk10 − cut10 (длины 1–7)", ("talk10", "in"), ("cut10", "in"), +1, 0.10, 0.15),
    ("H2 опора на смысл: talk10 − он же с речью чужого примера", ("talk10", "in"), ("talk10", "in_shuf"), +1, 0.10, 0.15),
    ("H3 неспецифичность: shuffle10 − cut10", ("shuffle10", "in"), ("cut10", "in"), -1, 0.02, 0.0),
    ("H4 цена уровня: solo − talk10", ("solo", "in"), ("talk10", "in"), +1, 0.10, 0.15),
]


def power(mu, sd, n, sign, thr, reps=200000, seed=0):
    """Доля наборов, где односторонняя граница (точка ∓ t·sd/√n) проходит порог в нужную сторону."""
    r = np.random.default_rng(seed); x = r.normal(mu, sd, (reps, n)); m = x.mean(1); h = tq(1 - ALPHA, n - 1) * x.std(1, ddof=1) / np.sqrt(n)
    return float(((m - h) > thr).mean()) if sign > 0 else float(((m + h) < thr).mean())


def diffs(runs, x, y):
    common = sorted(set(sr.seeds_of(runs, x[0])) & set(sr.seeds_of(runs, y[0])))
    return sr.last(runs, x[0], x[1], common) - sr.last(runs, y[0], y[1], common)


def main(paths, jout=None):
    runs = sr.load(paths); out = {"alpha_each": ALPHA, "n": N, "t_quantile": tq(1 - ALPHA, N - 1), "hyp": {}}
    print(f"α на гипотезу {ALPHA:.4f} (одностороннее), t({1 - ALPHA:.4f}; {N - 1}) = {out['t_quantile']:.4f}; оценка Монте-Карло, 200 000 наборов")
    for name, x, y, sign, thr, sie in HYP:
        d = diffs(runs, x, y); mu, sd = float(d.mean()), float(d.std(ddof=1))
        p_sie, p_obs = power(sie, sd, N, sign, thr), power(mu, sd, N, sign, thr)
        out["hyp"][name] = {"wave1_mean": mu, "wave1_sd": sd, "n_wave1": int(len(d)), "threshold": thr, "sie": sie, "power_at_sie": p_sie, "power_at_wave1": p_obs}
        print(f"{name}: первая волна {mu:+.4f}, ст. откл. {sd:.4f} (сидов {len(d)}); порог {thr:+.2f}, НИЭ {sie:+.2f}; мощность при НИЭ {p_sie:.4f}, при разности первой волны {p_obs:.4f}")
    if jout: json.dump(out, open(jout, "w"), ensure_ascii=False, indent=1)
    return out


def selftest():
    """Знаки и уровни: при истинной разности на пороге мощность ≈ α; далеко за порогом — ≈ 1; для H3 — зеркально."""
    ok = True
    for sign, thr, mu, want in ((+1, .1, .1, "≈α"), (+1, .1, .3, "≈1"), (-1, .02, .02, "≈α"), (-1, .02, -.05, "≈1"), (+1, .1, 0., "≈0")):
        p = power(mu, .02, N, sign, thr, reps=100000)
        good = abs(p - ALPHA) < .004 if want == "≈α" else (p > .999 if want == "≈1" else p < 1e-4)
        ok &= good; print(("OK  " if good else "ПРОВАЛ ") + f"знак {sign:+d}, порог {thr}, истинная {mu}: мощность {p:.4f} ({want})")
    print("ИТОГ selftest:", "OK" if ok else "ПРОВАЛ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    a = sys.argv[1:]; j = None
    if "--json" in a: i = a.index("--json"); j = a[i + 1]; a = a[:i] + a[i + 2:]
    main(a, j)
