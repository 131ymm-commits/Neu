"""Проверяющий, LADDER-01 р3, вопрос 2: откуда log κ = +0,27 при G ≈ 0 на L3. Только сырой вывод пилота и мой κ (recompute_r3.py).
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 kappa_r3.py <корень>"""
import json, math, sys, os
import numpy as np
sys.argv = [sys.argv[0], sys.argv[1]]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import importlib.util
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "recompute_r3.py"))
ROOT = sys.argv[1]
rc = importlib.util.module_from_spec(spec)
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
SEEDS = rc.SEEDS; auc = rc.auc; ci = rc.ci; cross = rc.run_mean_cross
kf = rc.EXC[1][0]; codes = rc.AREAS[1]; TK = [codes[j] for j in kf]
def curve(s, name): c = rc.R["cause"][s]; return np.asarray(next(x for x in c["refs"] + c["arms"] if x["arm"] == name)["curve"], float)

def lk_trunc(yo, yr):
    g = cross(yr, auc(yo)); return 0. if g is None else -math.log(max(g, 1 / 12000))
def lk_sym(yo, yr):
    """Симметричный κ: ветвь медленнее — растягиваю ссылку (как код); быстрее — растягиваю ветвь до AUC ссылки, знак минус."""
    g = cross(yr, auc(yo))
    if g is not None and g < 1 - 1e-12: return -math.log(max(g, 1 / 12000))
    g2 = cross(yo, auc(yr)); return 0. if g2 is None else math.log(max(g2, 1 / 12000))

print("== 1. По задачам: G задачи, log κ с усечением, симметричный log κ (среднее по 10 сидам) — L_base_L3 против LR90")
rows = {}
for j, t in zip(kf, TK):
    G = [auc(curve(s, "LR90")[:, j]) - auc(curve(s, "L_base_L3")[:, j]) for s in SEEDS]
    L = [lk_trunc(curve(s, "L_base_L3")[:, j], curve(s, "LR90")[:, j]) for s in SEEDS]
    Ls = [lk_sym(curve(s, "L_base_L3")[:, j], curve(s, "LR90")[:, j]) for s in SEEDS]
    rows[t] = (G, L, Ls)
    print(f" задача {t}: G {np.mean(G):+.4f} (ст.откл. {np.std(G, ddof=1):.4f}); log κ усеч. {np.mean(L):+.4f}; симм. {np.mean(Ls):+.4f}; "
          f"доля сидов с log κ = 0: {np.mean(np.array(L) == 0):.1f}; max log κ {max(L):.3f}")
    print("    по сидам G:", " ".join(f"{v:+.3f}" for v in G)); print("    по сидам log κ:", " ".join(f"{v:.3f}" for v in L))
LK = np.mean([rows[t][1] for t in TK], 0); LKs = np.mean([rows[t][2] for t in TK], 0)
print(" среднее по задачам (как код):", [round(v, 4) for v in ci(LK)], "; симметричное:", [round(v, 4) for v in ci(LKs)])
for t in TK: print(f"  вклад задачи {t} в среднее log κ: {np.mean(rows[t][1]) / len(TK):+.4f}")

print("\n== 2. κ на средней по задачам кривой (сначала среднее задач, потом κ)")
La = [lk_trunc(curve(s, "L_base_L3")[:, kf].mean(1), curve(s, "LR90")[:, kf].mean(1)) for s in SEEDS]
Las = [lk_sym(curve(s, "L_base_L3")[:, kf].mean(1), curve(s, "LR90")[:, kf].mean(1)) for s in SEEDS]
print(" усеч.:", [round(v, 4) for v in ci(La)], " симм.:", [round(v, 4) for v in ci(Las)])

print("\n== 3. Нуль «свежая против свежей» в той же мере на «жизни» (R90alt против R90, область 1, задачи in_FT; кривые s = ½)")
def lref(s, arm, ar): return np.asarray(rc.ref(s, arm, ar)["curve"], float)
for ar in (1, 2, 3):
    kfa = rc.EXC[ar][0]; cds = [rc.AREAS[ar][j] for j in kfa]
    per = {t: [lk_trunc(lref(s, "R90alt", ar)[:, j], lref(s, "R90", ar)[:, j]) for s in SEEDS] for j, t in zip(kfa, cds)}
    pers = {t: [lk_sym(lref(s, "R90alt", ar)[:, j], lref(s, "R90", ar)[:, j]) for s in SEEDS] for j, t in zip(kfa, cds)}
    m = np.mean([per[t] for t in cds], 0); ms = np.mean([pers[t] for t in cds], 0)
    print(f" область {ar}: среднее log κ (усеч.) {[round(v, 4) for v in ci(m)]}; симм. {[round(v, 4) for v in ci(ms)]}; по задачам усеч.: "
          + ", ".join(f"{t}: {np.mean(per[t]):+.3f}" for t in cds))

print("\n== 4. Форма кривых задачи 17 (среднее по сидам; точки 0, 1, 2, 5, 10, 30, 60, 120)")
for name in ("LR90", "L_base_L3", "L_base_L1"):
    c = np.mean([curve(s, name)[:, kf[1]] for s in SEEDS], 0); print(f" {name}: " + " ".join(f"{c[i]:.3f}" for i in (0, 1, 2, 5, 10, 30, 60, 120)))
print(" угадывание задачи 17:", rc.CH["17"])

print("\n== 5. Задачи 16 и 23: старт и середина (среднее по сидам)")
for j, t in ((kf[0], 16), (kf[2], 23)):
    for name in ("LR90", "L_base_L3"):
        c = np.mean([curve(s, name)[:, j] for s in SEEDS], 0); print(f" {t} {name}: " + " ".join(f"{c[i]:.3f}" for i in (0, 1, 2, 5, 10, 30, 60, 120)))

print("\n== 6. Доли закрытия: симметричный log κ вместо усечённого (знаменатель — свой)")
def mean_lk(s, name, rname, f): return np.mean([f(curve(s, name)[:, j], curve(s, rname)[:, j]) for j in kf])
for name, rname in (("L_int1", "LR90nb"), ("L_int2", "LR90nb"), ("L_int3", "LR90"), ("L_int3_dmg", "LR90"), ("L_int4", "LR90"), ("L_int4_rand", "LR90"), ("L_int5", "LR90")):
    K = np.array([mean_lk(s, name, rname, lk_trunc) for s in SEEDS]); Ks = np.array([mean_lk(s, name, rname, lk_sym) for s in SEEDS])
    print(f" {name}: log κ усеч. {K.mean():+.4f}, симм. {Ks.mean():+.4f}; доля усеч. {1 - K.mean() / LK.mean():+.3f}, симм. {1 - Ks.mean() / LKs.mean():+.3f}")
