"""Проверяющий, LADDER-01 р4 (регистрация). Мощность ворот В2 при n = 60: каждые ворота и все вместе.
Три мира: (А) средние и ковариация пилота (подстановка); (Б) мир автора — без смещения меры (как tost_power); (В) бутстреп сидов пилота.
Ворота — по PREREG §3.2: TOST 90 % (t₀,₉₅), ε = 0,05 у R90alt, ρ = 0,1 у R90slow2/4; перенос вверх — знак.
Не импортирует kid/ladder_read.py и kid/tstat.py; данные пилота — через recompute_r3.py (свой код р3, сырой вывод пилота уже разобран).
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 gates_power_r4.py <корень репозитория>"""
import sys, os, io, contextlib, importlib.util, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
R3 = os.path.join(HERE, "..", "2026-12-15_LADDER-01_3", "recompute_r3.py")
spec = importlib.util.spec_from_file_location("rc", R3); rc = importlib.util.module_from_spec(spec)
argv0 = sys.argv; sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
sys.argv = argv0
SEEDS = rc.SEEDS; aa = rc.area_auc; t_q = rc.t_q
def cv(s, arm, ar): return np.asarray(rc.ref(s, arm, ar)["curve"], float)
EPS, RHO = .05, .1
cols, names, mu_b = [], [], []
for ar in (1, 2, 3):
    kf = rc.EXC[ar][0]
    r90 = np.array([aa(cv(s, "R90", ar), kf) for s in SEEDS]); alt = np.array([aa(cv(s, "R90alt", ar), kf) for s in SEEDS])
    cols += [alt - (1 + EPS) * r90 + EPS, alt - (1 - EPS) * r90 - EPS]; names.append(f"neg|{ar}")
    mu_b += [EPS * (1 - r90.mean()), -EPS * (1 - r90.mean())]
    for k in (2, 4):
        got = np.array([aa(cv(s, f"R90slow{k}", ar)[::k], kf) for s in SEEDS]); ex = np.array([aa(cv(s, "R90", ar)[: 120 // k + 1], kf) for s in SEEDS])
        b = r90 - ex; cols += [got - ex + RHO * b, got - ex - RHO * b]; names.append(f"slow{k}|{ar}")
        mu_b += [RHO * b.mean(), -RHO * b.mean()]
M = np.array(cols).T  # 10 сидов × 18 контрастов
mu_a = M.mean(0); S = np.cov(M, rowvar=False); mu_b = np.array(mu_b)
print("== контрасты пилота (n = 10): среднее нижней и верхней стороны; доля известной величины (для slow) или FT-единицы")
for i, nm in enumerate(names):
    print(f" {nm:9s} lo {mu_a[2 * i]:+.5f} (мир Б {mu_b[2 * i]:+.5f})  hi {mu_a[2 * i + 1]:+.5f} (мир Б {mu_b[2 * i + 1]:+.5f})  "
          f"ст. откл. {math.sqrt(S[2 * i, 2 * i]):.5f} / {math.sqrt(S[2 * i + 1, 2 * i + 1]):.5f}")


def sim(mu, n, sims=20000, seed=20261216, boot=False):
    r = np.random.default_rng(seed)
    if boot:
        idx = r.integers(0, len(M), (sims, n)); X = M[idx]
    else:
        X = r.multivariate_normal(mu, S, size=(sims, n), method="svd")
    m = X.mean(1); h = t_q(.95, n - 1) * X.std(1, ddof=1) / math.sqrt(n)
    ok = (m[:, 0::2] - h[:, 0::2] > 0) & (m[:, 1::2] + h[:, 1::2] < 0)
    return ok.mean(0), ok.all(1).mean()


out = {}
for n in (20, 60):
    pa, alla = sim(mu_a, n); pb, allb = sim(mu_b, n); pc, allc = sim(None, n, boot=True)
    out[n] = {"names": names, "pilot_mvn": [round(float(v), 4) for v in pa], "pilot_mvn_all": round(float(alla), 4),
              "no_bias": [round(float(v), 4) for v in pb], "no_bias_all": round(float(allb), 4),
              "boot": [round(float(v), 4) for v in pc], "boot_all": round(float(allc), 4)}
    print(f"\n== n = {n}: доля опытов, где ворота проходят (20 000 опытов)")
    for i, nm in enumerate(names): print(f" {nm:9s} пилот (МНР) {pa[i]:.4f}   без смещения {pb[i]:.4f}   бутстреп сидов {pc[i]:.4f}")
    print(f" ВСЕ 9:    пилот (МНР) {alla:.4f}   без смещения {allb:.4f}   бутстреп сидов {allc:.4f}")
# сверка мира Б с числами автора (gates.*.tost_power, ρ 0,1 / ε 0,05, n 20 и 60)
d = json.load(open(os.path.join(ROOT, "gha_out/ladder_pilot_sum4/pilot_sum4.json")))
print("\n== сверка мира Б с tost_power сводки 4 (автор, 4000 опытов)")
for i, nm in enumerate(names):
    key = "0.05" if nm.startswith("neg") else "0.1"; tp = d["gates"][nm]["tost_power"][key]
    print(f" {nm:9s} n 20: автор {tp['20']}, мой {out[20]['no_bias'][i]}; n 60: автор {tp['60']}, мой {out[60]['no_bias'][i]}")
json.dump(out, open(os.path.join(HERE, "gates_power_r4.json"), "w"), ensure_ascii=False, indent=1)
