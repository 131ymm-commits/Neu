"""Проверяющий, LADDER-01 р5: зависит ли граница утверждения c* (мощность 0,8 при n = 60, уровень 0,01) от величины разрыва.
power_b3 моделирует мир со средним разрывом g пилота и ковариацией пилота; проверка закрытия стоит на (c − ½)·g. Здесь — тот же код
модуля (R.power_b3, сид 0, 4000 опытов, как в сводке 5), но средний разрыв сдвинут: G' = G − ḡ + g' (ковариация та же).
g' — пилот (0,2306), нижние границы его интервала, ¾ и ½ пилота. Вход — json пилота (сиды 900–909; в тест не входят; разобраны сводками 1–5).
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 cstar_gap_r5.py <корень репозитория>"""
import json, math, os, sys
import numpy as np
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import ladder_read as R
from tstat import tq
fx = json.load(open(os.path.join(ROOT, "experiments/2026-12-15_LADDER-01/exclusions_pilot.json")))["exclusions"]
Cz = [json.load(open(os.path.join(ROOT, f"gha_out/ladder_p{s}_cause/cause.json"))) for s in range(900, 910)]
codes1 = Cz[0]["areas"]["1"]; kf = [codes1.index(c) for c in fx["1"]["in_FT"]]
cur = lambda d, nm: next(x for x in d["refs"] + d["arms"] if x["arm"] == nm)["curve"]
G = np.array([R.logk_sym_mean(cur(d, "L_base_L3"), cur(d, "LR90"), kf) for d in Cz])
K = {nm: np.array([R.logk_sym_mean(cur(d, nm), cur(d, rf), kf) for d in Cz]) for nm, rf in R.CAUSE_ARMS}
g0 = float(G.mean()); sg = float(G.std(ddof=1)); n0 = len(G)
lo95 = g0 - tq(.975, n0 - 1) * sg / math.sqrt(n0); lo80 = g0 - tq(.9, n0 - 1) * sg / math.sqrt(n0)
grid = [round(.5 + .01 * i, 2) for i in range(51)]
rows = {"g_pilot": round(g0, 4), "g_sd": round(sg, 4), "g_lo80": round(lo80, 4), "g_lo95": round(lo95, 4), "hyp": {}}
print(f"разрыв пилота {g0:.4f} (ст. откл. {sg:.4f}); нижняя граница 80 % (одностор. 90 %) {lo80:.4f}; 95 % {lo95:.4f}")
for gname, gv in (("пилот", g0), ("¾ пилота", .75 * g0), ("нижняя 80 %", lo80), ("½ пилота", .5 * g0), ("нижняя 95 %", lo95)):
    Gs = G - g0 + gv; line = []
    for nm, cn in R.B3_HYP:
        pw = [R.power_b3(Gs, K[nm], None, 60, close_x=c, close_c=0.) if cn is None else R.power_b3(Gs, K[nm], K[cn], 60, close_x=c, close_c=0.) for c in grid]
        cs = next((c for c, p in zip(grid, pw) if p >= .8), None)
        # мощность при c* пилота (сводка 5) в этом мире
        cs_pilot = {"L_int1": .69, "L_int2": .71, "L_int3": .63, "L_int4": .68, "L_int5": .61}[nm]
        p_at = pw[grid.index(cs_pilot)]
        rows["hyp"].setdefault(nm, {})[gname] = {"g": round(gv, 4), "c_star": cs, "power_at_cstar_pilot": round(p_at, 3)}
        line.append(f"{nm}: c* {cs}, мощность при c* пилота {p_at:.3f}")
    print(f"{gname} (g = {gv:.4f}): " + "; ".join(line))
json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cstar_gap_r5.json"), "w"), ensure_ascii=False, indent=1)
