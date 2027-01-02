"""Проверяющий, LADDER-01 р3: дополнительные расчёты (сначала шли строками в оболочке; здесь собраны для повтора).
1) G без задачи 17 и только по 17 (L1, L2, L3); голова кривой в точке 0. 2) Хвост и конец кривых по задачам и ветвям «жизни».
3) Концы по сидам: задачи 17, 24, 16; задача 17 в «причине». 4) Мощность a_freeze при ст. откл. FT как у нуля R90alt−R90.
5) Расписание: LPT, быстрый путь te, отсечения поверх него. Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 extra_r3.py <корень>"""
import sys, os, io, contextlib, importlib.util, math, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
spec = importlib.util.spec_from_file_location("rc", os.path.join(HERE, "recompute_r3.py")); rc = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0], ROOT]
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(rc)
S = rc.SEEDS; auc = rc.auc; ci = rc.ci
def cv(s, name): c = rc.R["cause"][s]; return np.asarray(next(x for x in c["refs"] + c["arms"] if x["arm"] == name)["curve"], float)
r4 = lambda v: [round(float(x), 4) for x in v]

print("== 1. G = AUC_LR90 − AUC_L_base по наборам задач области 1 (индексы в области: 16→0, 17→1, 23→7)")
for L in ("L1", "L2", "L3"):
    for idx, lab in (([0, 1, 7], "in_FT 16, 17, 23"), ([0, 7], "без 17"), ([1], "только 17"), ([0, 1, 2, 3, 4, 5, 7], "in_all")):
        print(f" {L} {lab}: {r4(ci([np.mean([auc(cv(s, 'LR90')[:, j]) - auc(cv(s, f'L_base_{L}')[:, j]) for j in idx]) for s in S]))}")
    print(f" {L} точка 0 (снимок − свежая, in_FT): {np.mean([cv(s, f'L_base_{L}')[0, [0, 1, 7]].mean() - cv(s, 'LR90')[0, [0, 1, 7]].mean() for s in S]):+.3f}")

print("\n== 2. Хвост (МНК × 12 по последним 13 точкам) / конец кривой, среднее по сидам; [FT] [все] [пол] — по исключениям пилота")
def cur(s, arm, ar, j):
    return np.asarray(rc.ref(s, arm, ar)["curve"] if arm.startswith("R") else rc.chain(s, arm)["areas"][ar - 1]["curve"], float)[:, j]
X13 = np.c_[np.ones(13), np.arange(13)]
for ar, codes in rc.AREAS.items():
    for j, t in enumerate(codes):
        row = []
        for arm in ("R90", "Rsize", "base", "a_freeze", "g_sp"):
            sl = [np.linalg.lstsq(X13, cur(s, arm, ar, j)[-13:], rcond=None)[0][1] * 12 for s in S]; en = [cur(s, arm, ar, j)[-1] for s in S]
            row.append(f"{arm} {np.mean(sl):+.3f}/{np.mean(en):.3f}")
        tag = "FT" if j in rc.EXC[ar][0] else ("все" if j in rc.EXC[ar][1] else "пол")
        print(f" {ar}/{t} [{tag}] угад. {rc.CH[str(t)]:.3f}: " + "; ".join(row))

print("\n== 3. Концы кривых по сидам 900–909")
for ar, j, t in ((1, 1, 17), (2, 0, 24), (1, 0, 16)):
    for arm in ("R90", "Rsize", "base", "g_sp", "a_freeze"):
        print(f" задача {t} {arm:8s}: " + " ".join(f"{cur(s, arm, ar, j)[-1]:.2f}" for s in S))
for name in ("LR90", "L_base_L3", "L_int1"):
    print(f" «причина», задача 17, {name:9s}: " + " ".join(f"{cv(s, name)[-1, 1]:.2f}" for s in S))

print("\n== 4. Мощность a_freeze: ст. откл. FT1–3 заменены на ст. откл. нуля R90alt − R90 (корреляции те же)")
keys = ["FT1", "FT2", "FT3", "R0", "R1", "R2"]; arm = "a_freeze"
M = np.array([rc.DV[arm][k] for k in keys]).T; Sg = np.cov(M, rowvar=False)
mu = np.array([.1 * (1 - rc.FT[f"{arm}|{k[2]}"]["auc_r"]) if k.startswith("FT") else .05 * float(np.mean(rc.DV[arm]["Rjj" + k[1]])) for k in keys])
f = np.ones(6)
for i, ar in enumerate((1, 2, 3)):
    kf = rc.EXC[ar][0]; d = [rc.area_auc(rc.ref(s, "R90alt", ar)["curve"], kf) - 1.1 * rc.area_auc(rc.ref(s, "R90", ar)["curve"], kf) + .1 for s in S]
    f[i] = np.std(d, ddof=1) / math.sqrt(Sg[i, i])
S2 = Sg * np.outer(f, f)
def power(mu, Sx, n, sims=20000, seed=7):
    r = np.random.default_rng(seed); k = len(mu); L_ = np.linalg.cholesky(Sx + 1e-15 * np.eye(k))
    Z = r.standard_normal((sims, n, k)) @ L_.T + mu; t = Z.mean(1) / (Z.std(1, ddof=1) / math.sqrt(n)); return (t > rc.t_q(.975, n - 1)).all(1).mean()
for n in (20, 34, 40): print(f" n = {n}: своя ковариация {power(mu, Sg, n):.3f}; ст. откл. нуля {power(mu, S2, n):.3f}")

print("\n== 5. Расписание (модель пула, как sched_r3.py): LPT, быстрый путь te, отсечения")
src = open(os.path.join(HERE, "sched_r3.py"), encoding="utf-8").read().split("tot = {}")[0]; g = {"__name__": "sched"}
sys.argv = ["x", ROOT]; exec(src, g)
cuts = [("нет", ()), ("1", ("L_base_L1", "L_base_L2")), ("1–4", ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea", "R90slow4", "R90dmg")),
        ("1–5", ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea", "R90slow4", "R90dmg", "child_nb", "L_int2", "LR90nb", "L_int1"))]
res = {}
for s in S:
    A, Bb, C = g["load"](s, "lifeA"), g["load"](s, "lifeB"), g["load"](s, "cause")
    a = {x["arm"]: x["sec"] for x in C["arms"]}; C2 = json.loads(json.dumps(C))
    for x in C2["arms"]:
        if x["arm"] in ("L_int4", "L_int4_rand"): x["sec"] = a["L_base_L3"]
    life = g["simulate"](g["life_stages"](A)) + g["simulate"](g["life_stages"](Bb))
    st = g["cause_stages"](C); st[1] = (st[1][0], sorted(st[1][1], key=lambda q: -q[1])); res.setdefault(("LPT", "нет"), []).append((life + g["simulate"](st)) / 60)
    for name, drop in cuts:
        for lab, CC in (("как в пилоте", C), ("быстрый te", C2)):
            res.setdefault((lab, name), []).append((g["simulate"](g["life_stages"](A, drop)) + g["simulate"](g["life_stages"](Bb, drop)) + g["simulate"](g["cause_stages"](CC, drop))) / 60)
    print(f" {s} {C['cpu'][:24]}: детство {C['child']['sec'] / 60:.1f}, L_base_L3 {a['L_base_L3'] / 60:.1f}, L_int4 {a['L_int4'] / 60:.1f}, L_int4_rand {a['L_int4_rand'] / 60:.1f} мин")
for k, v in res.items(): print(f" {k[0]}, отсечения {k[1]}: {np.mean(v):.1f} мин на сид; сидов в 120 ч: {int(7200 // np.mean(v))}")
