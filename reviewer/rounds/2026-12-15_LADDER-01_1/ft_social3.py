# LADDER-01, замысел, раунд 1 проверяющего. Архив SOCIAL-3 после итогов (отчёт 15.12). Запуск: python3 <файл> gha_out (из корня репозитория).
# FT_i (Continual World, 2105.10919, §4.1) on SOCIAL-3 archive: grow100 (old) vs scratch (fresh, H 100), per new task, 12 seeds.
import json, os, sys
import numpy as np
root = sys.argv[1]
rep = {0, 2, 4, 8, 9}
def load(arm, s):
    d = f"{root}/kpart_s{s}r" if s in rep else f"{root}/kpart_s{s}"
    return json.load(open(f"{d}/{arm}_s{s}.json"))
def auc(curve, key="new_in"):
    st = np.array([c["step"] for c in curve], float); A = np.array([c[key] for c in curve], float)  # [points, tasks]
    return np.trapezoid(A, st, axis=0) / (st[-1] - st[0]), A[-1], st
names = None; FT, dAUC, dFin, aucR, finR = [], [], [], [], []
for s in range(12):
    o, f = load("grow100", s), load("scratch", s)
    names = o["new"]
    ao, fo, st = auc(o["curve"]); af, ff, st2 = auc(f["curve"]); assert (st == st2).all()
    FT.append((ao - af) / (1 - af)); dAUC.append(ao - af); dFin.append(fo - ff); aucR.append(af); finR.append(ff)
FT, dAUC, dFin, aucR, finR = map(np.array, (FT, dAUC, dFin, aucR, finR))
print("points", len(st), "steps", st[0], st[-1])
for j, n in enumerate(names):
    print(f"{n[:28]:28s} AUCref {aucR[:,j].mean():.3f} finref {finR[:,j].mean():.3f} | dFin {dFin[:,j].mean():+.3f} dAUC {dAUC[:,j].mean():+.3f} FT {FT[:,j].mean():+.3f} sdFT {FT[:,j].std(ddof=1):.3f} sd_dAUC {dAUC[:,j].std(ddof=1):.3f}")
print("mean8: dFin %+.4f dAUC %+.4f FT %+.4f" % (dFin.mean(), dAUC.mean(), FT.mean()))
