"""Проверяющий, LADDER-01 р4 (регистрация). Мощность правила В3 своим кодом (без kid/ladder_read.py):
(1) сверка мира «чистой причины» (закрытие 1, контроль 0) с power_b3 сводки 4;
(2) мощность при закрытии c ∈ {0,55; 0,6; 0,75; 1}, контроль 0 и контроль как в пилоте; c* — закрытие, при котором мощность 0,8 (n = 60);
(3) вероятность вердиктов теста при средних пилота (подстановка) — для моих предсказаний.
Уровень одной проверки — 0,01 односторонне (первый шаг Холма; нижняя граница мощности). Шкала — симметричный log κ, задачи FT области 1.
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 power_b3_r4.py <корень>"""
import sys, os, io, contextlib, importlib.util, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "..", "2026-12-15_LADDER-01_3", "recompute_r3.py")); rc = importlib.util.module_from_spec(spec)
argv0 = sys.argv; sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
sys.argv = argv0
SEEDS = rc.SEEDS; auc = rc.auc; cross = rc.run_mean_cross; t_q = rc.t_q; t_cdf = rc.t_cdf
def lk_sym(yo, yr):
    g = cross(yr, auc(yo))
    if g is not None and g < 1 - 1e-12: return -math.log(max(g, 1 / 12000))
    g2 = cross(yo, auc(yr)); return 0. if g2 is None else math.log(max(g2, 1 / 12000))
kf = rc.EXC[1][0]
def curve(s, name): c = rc.R["cause"][s]; return np.asarray(next(x for x in c["refs"] + c["arms"] if x["arm"] == name)["curve"], float)
def LK(s, nm, rf): return float(np.mean([lk_sym(curve(s, nm)[:, j], curve(s, rf)[:, j]) for j in kf]))
REF = {"L_int1": "LR90nb", "L_int2": "LR90nb", "L_int3": "LR90", "L_int3_dmg": "LR90", "L_int4": "LR90", "L_int4_rand": "LR90", "L_int5": "LR90"}
HYP = {"L_int1": None, "L_int2": None, "L_int3": "L_int3_dmg", "L_int4": "L_int4_rand", "L_int5": None}
G = np.array([LK(s, "L_base_L3", "LR90") for s in SEEDS]); K = {nm: np.array([LK(s, nm, rf) for s in SEEDS]) for nm, rf in REF.items()}
g = G.mean(); print(f"разрыв (симм. log κ): {g:+.4f}, ст. откл. {G.std(ddof=1):.4f}")
for nm in REF: print(f" {nm:12s} log κ {K[nm].mean():+.4f} (ст. откл. {K[nm].std(ddof=1):.4f}); закрытие 1 − K/разрыв = {1 - K[nm].mean() / g:+.3f}; корр. с разрывом {np.corrcoef(G, K[nm])[0, 1]:+.2f}")


def power(nm, cx, cc, n, sims=20000, seed=7, alpha=.01, means=False):
    cn = HYP[nm]; V = np.column_stack([G, K[nm]] + ([K[cn]] if cn else [])); S = np.cov(V, rowvar=False)
    mu = V.mean(0) if means else np.array([g, (1 - cx) * g] + ([(1 - cc) * g] if cn else []))
    Z = np.random.default_rng(seed).multivariate_normal(mu, S, size=(sims, n), method="svd")
    crit = t_q(1 - alpha, n - 1); tst = lambda A: A.mean(1) / (A.std(1, ddof=1) / math.sqrt(n))
    gap = Z[..., 0]; ok = (tst(gap) > crit) & (tst(.5 * gap - Z[..., 1]) > crit)
    if cn: ok &= tst(Z[..., 2] - .5 * gap) > crit
    return float(ok.mean())


d = json.load(open(os.path.join(ROOT, "gha_out/ladder_pilot_sum4/pilot_sum4.json")))["power_b3"]["hyp"]
print("\n== (1) мир «чистой причины» (закрытие 1, контроль 0): мой / сводка 4")
for nm in HYP: print(f" {nm}: n 20 {power(nm, 1, 0, 20):.3f} / {d[nm]['alt']['20']};  n 60 {power(nm, 1, 0, 60):.3f} / {d[nm]['alt']['60']}")
print("\n== (2) мощность при n = 60 по закрытию c (контроль 0 | контроль как в пилоте)")
out = {}
for nm, cn in HYP.items():
    cc_p = (1 - K[cn].mean() / g) if cn else 0.
    row = {c: (power(nm, c, 0., 60), power(nm, c, cc_p, 60)) for c in (.55, .6, .65, .7, .75, .85, 1.)}
    lo, hi = .5, 1.
    for _ in range(14):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if power(nm, mid, 0., 60, sims=8000) < .8 else (lo, mid)
    out[nm] = {"c_star_ctl0": round(hi, 3), "rows": {str(c): [round(a, 3), round(b, 3)] for c, (a, b) in row.items()}, "ctl_pilot_closure": round(cc_p, 3)}
    print(f" {nm}: " + "; ".join(f"c {c}: {a:.3f} | {b:.3f}" for c, (a, b) in row.items()) + f";  c* (мощность 0,8, контроль 0) ≈ {hi:.3f}"
          + (f"; закрытие контроля в пилоте {cc_p:+.3f}" if cn else ""))
print("\n== (3) средние пилота (подстановка), n = 60: доля опытов, где p_X ≤ 0,01 (Холм отвергает наверняка)")
for nm in HYP: print(f" {nm}: {power(nm, 0, 0, 60, means=True):.4f}")
json.dump(out, open(os.path.join(HERE, "power_b3_r4.json"), "w"), ensure_ascii=False, indent=1)
