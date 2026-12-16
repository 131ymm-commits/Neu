"""Проверяющий, LADDER-01 р5: запас мощности нуля ворот В3 к разбросу. Разброс нуля в сводке 5 — по замене (R90alt/R90 «жизни», область 1),
а в тесте нуль — LR90alt/LR90 «причины» (s = 1, своя подача). Здесь: мощность TOST |log κ| < 0,05 при n = 60 и 20 (R.tost_power, сид 0,
4000 опытов, как в сводке 5) при ст. откл. нуля ×1…×3 к замене, и тот же расчёт формулой 2Φ(ε√n/σ − t₀,₉₅) − 1.
Ещё: интервал 90 % нуля замены на n = 10 (решение ворот на пилоте, если бы их считали) — из среднего и ст. откл. power_cstar.json.
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 gate_null_margin_r5.py <корень>"""
import json, math, os, sys
import numpy as np
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import ladder_read as R
from tstat import tq
fx = json.load(open(os.path.join(ROOT, "experiments/2026-12-15_LADDER-01/exclusions_pilot.json")))["exclusions"]
L = R.merge_life([json.load(open(os.path.join(ROOT, f"gha_out/ladder_p{s}_{p}/{p}.json"))) for s in range(900, 910) for p in ("lifeA", "lifeB")])
codes1 = L[0]["areas"]["1"]; kf = [codes1.index(c) for c in fx["1"]["in_FT"]]
r1 = lambda d, nm: next(r for r in d["refs"] if r["arm"] == nm and r["area"] == 1)["curve"]
x0 = np.array([R.logk_sym_mean(r1(d, "R90alt"), r1(d, "R90"), kf) for d in L]); e = R.EPS_B3; m0, s0 = float(x0.mean()), float(x0.std(ddof=1))
pc = json.load(open(os.path.join(ROOT, "gha_out/ladder_pilot_sum5/power_cstar.json")))["gates_b3_power"]
print("нуль замены: среднее", round(m0, 4), "ст. откл.", round(s0, 4), "| power_cstar.json null_pilot:", pc["null_pilot"])
h90 = tq(.95, 9) * s0 / math.sqrt(10); h95 = tq(.975, 9) * s0 / math.sqrt(10)
print(f"интервал 90 % (n = 10): [{m0 - h90:+.4f}; {m0 + h90:+.4f}] — внутри ±{e}: {m0 - h90 > -e and m0 + h90 < e}; 95 %: [{m0 - h95:+.4f}; {m0 + h95:+.4f}] — внутри: {m0 - h95 > -e and m0 + h95 < e}")
Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2)))
z = (x0 - m0) / s0
for mult in (1., 1.5, 2., 2.5, 3.):
    xs = z * s0 * mult; row = []
    for n in (20, 60):
        p_code = R.tost_power(np.c_[xs + e, xs - e], [e, -e], n); p_f = max(0., 2 * Phi(e * math.sqrt(n) / (s0 * mult) - tq(.95, n - 1)) - 1)
        row.append(f"n {n}: {p_code:.3f} (формула {p_f:.3f})")
    print(f"ст. откл. ×{mult} ({s0 * mult:.4f}): " + "; ".join(row))
sig80 = e * math.sqrt(60) / (tq(.95, 59) + 1.2815516)
print(f"ст. откл. нуля, при котором мощность n = 60 падает до 0,8 (формула): {sig80:.4f} = ×{sig80 / s0:.2f} к замене")
