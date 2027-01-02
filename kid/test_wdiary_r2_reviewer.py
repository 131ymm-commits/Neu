"""Самопроверка проверяющего для правок kid/wdiary.py после пилота (WEIGHTS-01 р2, ворота 5): добивает 23 живых мутанта моего набора
на четырёх самопроверках автора. Каждая проверка — по значению, вторым способом или шпионом на входе; пороги и сетки — из README §6–§7.
Без обучения: снимки — случайные веса GRU, записанные kid2.save. Запуск из корня: python3 <этот файл> → «ИТОГ: всё прошло».
WDIARY_DIR — папка с wdiary.py (по умолчанию kid/ репозитория)."""
# Копия автора (17.12.2026) файла проверяющего reviewer/rounds/2026-12-16_WEIGHTS-01_2/test_wdiary_r2_reviewer.py. Правки автора — четыре,
# под его же находки р2: № 3 — сетка М3ф с узлами 160, 192, 224 (проверка 1а) и место перемешанного вызова среди with_U (2в); № 1 — второй сдвиг без радиальной к W_B (4а, 4б);
# папка по умолчанию — папка этого файла. Остальное — дословно.
import os, sys, tempfile, shutil
os.environ.update(KID_CELL="gru", KID_ORDER="msb", KID_LEN="7")
for v in ("NOAH_SUBJ", "NOAH_GROWS", "NOAH_FINAL", "KID_TASKS", "KID_EMA", "KID_DREAMFRESH", "KID_GROW"): os.environ.pop(v, None)
KD = os.environ.get("WDIARY_DIR") or os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KD)
import numpy as np
import kid2 as K, gru, wsym
import wdiary as W
FAIL = []
def check(name, ok, info=""):
    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAIL.append(name))
REAL = {n: getattr(W, n) for n in ("accs", "trunc_full", "with_U", "nulls_pair", "truth_ladder")}   # настоящие — до подмен
rng = np.random.default_rng(20261216)
def rp(IN, H, r=rng, C=10):
    s = lambda *sh: r.normal(size=sh)
    return {"Wz": s(IN, H), "Uz": s(H, H), "bz": s(H), "Wr": s(IN, H), "Ur": s(H, H), "br": s(H), "Wn": s(IN, H), "Un": s(H, H), "bn": s(H), "Wo": s(H, C), "bo": s(C)}
def cos2(a, b): a, b = np.ravel(a), np.ravel(b); return float(a @ b / np.sqrt((a @ a) * (b @ b)))
# 1. Постоянные — по README (§6 второй пилот, §7 № 5, 14)
check("1а сетка М3ф 0…128, 160, 192, 224 и полный ранг, допуск 0,02, 400 примеров на задачу", W.RANKS_T == (0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 192, 224) and W.TOL_T == .02 and W.N_T == 400)
check("1б лестница начинается с σ = 0 (положительный контроль: восстановление 1, М10 0)", W.LADDER_SIG[0] == 0 and len(W.LADDER_SIG) == 7)
# 2. М3ф по задачам: сетка, допуск у границы (точные k/400), замыкание, перемешанный контроль — заглушка accs, настоящее усечение
H = 130; pa = rp(4, H); pb = {k: v + .1 * rng.normal(size=v.shape) for k, v in pa.items()}
st = {"R": None, "U": []}
DEV = {0: 200, 1: 150, 2: 120, 4: 100, 8: 80, 16: 40, 32: 20, 64: 9, 128: 8, H: 0}   # отклонение в примерах из 400 на худшей задаче
def tf(D, R): st["R"] = R; return REAL["trunc_full"](D, R)
def wu(pb_, pa_c, newU): st["U"].append(newU); return REAL["with_U"](pb_, pa_c, newU)
def fa(p, S, order):
    R = st["R"]; st["R"] = None
    return {"t1": 240 / 400, "t2": .5} if R is None else {"t1": (240 - DEV[R]) / 400, "t2": .5}
W.trunc_full, W.with_U, W.accs = tf, wu, fa
o2 = W.m3f_task(pa, pb, {"x": 1}, {"y": 2}, "msb", np.random.default_rng(3))
W.trunc_full, W.with_U, W.accs = REAL["trunc_full"], REAL["with_U"], REAL["accs"]
D2 = {g: pb["U" + g][:H, :H] - pa["U" + g] for g in "zrn"}; sh = st["U"][2 * len(o2["grid"])]  # правка автора: за перемешанным идут 6 вызовов нуля остатка (р2 № 3)
check("2а сетка при H 130: 0…64, 128 и 130", o2["grid"] == [0, 1, 2, 4, 8, 16, 32, 64, 128, 130], str(o2["grid"]))
check("2б 9/400 у R 64 не держит, 8/400 (0,6 − 0,58) у R 128 держит: ранг 128 на выборе и проверке",
      o2["select"]["func_rank"] == 128 and o2["confirm"]["func_rank"] == 128 and [r["holds"] for r in o2["select"]["rows"]][-3:] == [False, True, True])
check("2в перемешанный контроль: ΔU переставлен (не равен ΔU, те же элементы)",
      all(not np.allclose(sh[g] - pa["U" + g], D2[g]) and np.allclose(np.sort((sh[g] - pa["U" + g]).ravel()), np.sort(D2[g].ravel())) for g in "zrn"))
# 3. Нули пары: cos(Δ, W_A) по матрицам, база sign(p_A), знаки М2 — среднее 5 повторов (второй способ — свой поток)
pa = rp(44, 6); D = {k: rng.normal(size=v.shape) * (1 + (k == "Un")) for k, v in pa.items()}; pb = {k: pa[k] + D[k] for k in pa}
ema = {k: pa[k] - .3 * rng.normal(size=v.shape) for k, v in pa.items()}
nz = REAL["nulls_pair"](pa, pb, ema, 44, 6, 1000, (1e-3, 2e-3), 77, 0, 0)
check("3а cos(Δ, W_A) по каждой матрице — с W_A, не с W_B", all(abs(nz["cos_delta_wa"][k] - cos2(D[k], pa[k])) < 1e-12 for k in W.KEYS))
x = np.concatenate([pa[k].ravel() for k in W.KEYS]); y = np.concatenate([D[k].ravel() for k in W.KEYS])
check("3б база sign(p): знак весов A (не B) против знака сдвига", abs(nz["m4_bases"]["sign_p"]["agree"] - float((np.sign(x) == np.sign(y)).mean())) < 1e-12)
r3 = np.random.default_rng([77, 2, 0, 0]); fl = [W.gauge_share({k: D[k] * np.where(r3.random(D[k].shape) < .5, -1., 1.) for k in W.KEYS}, 44)["share_S"] for _ in range(5)]
check("3в знаки М2 — среднее 5 повторов своего потока rg(зерно, 2, пара, кто)", abs(nz["m2"]["signs_S"] - float(np.mean(fl))) < 1e-12)
# 4. М5 без радиальной: нуль знаков и 2/√N — вторым способом
pc = {k: pb[k] + rng.normal(size=v.shape) for k, v in pb.items()}
m5 = W.m5_radial(pa, pb, pc, np.random.default_rng(5))
a = np.concatenate([pa[k].ravel() for k in W.KEYS]); d1 = np.concatenate([(pb[k] - pa[k]).ravel() for k in W.KEYS]); d2 = np.concatenate([(pc[k] - pb[k]).ravel() for k in W.KEYS])
b_ = np.concatenate([pb[k].ravel() for k in W.KEYS])  # правка автора: второй сдвиг — без радиальной к W_B (р2 № 1)
rad = lambda v, a=a: v - (v @ a) / (a @ a) * a; xr, yr = rad(d1), rad(d2, b_)
check("4а нуль случайных знаков: cos(x, y·знаки) потоком меры", abs(m5["signs_null_all"] - cos2(xr, yr * np.where(np.random.default_rng(5).random(yr.shape) < .5, -1., 1.))) < 1e-12)
check("4б уровень 2/√N", abs(m5["chance_2_over_sqrtN_all"] - 2 / np.sqrt(xr.size)) < 1e-15 and abs(m5["all"] - cos2(xr, yr)) < 1e-12)
Dz = {k: np.ones(3) for k in ("a",)}
check("4в radial при нулевом P — сам Δ (ветвь pp = 0)", np.array_equal(W.radial(np.arange(4.), np.zeros(4)), np.arange(4.)))
# 5. γ: ровно две годные пары (третья — без сдвига), близнец — со своими весами
P0 = rp(44, 5); dd = {k: rng.normal(size=v.shape) for k, v in P0.items()}; P1 = {k: P0[k] + dd[k] for k in P0}
T0 = rp(44, 5); e1 = {k: rng.normal(size=v.shape) for k, v in T0.items()}
S5 = [{"kid": {"p": P0, "t": 0}, "twin": {"p": T0, "t": 0}}, {"kid": {"p": P1, "t": 100}, "twin": {"p": {k: T0[k] + e1[k] for k in T0}, "t": 100}},
      {"kid": {"p": P1, "t": 400}, "twin": {"p": {k: T0[k] + 4 * e1[k] for k in T0}, "t": 400}}]
g5k, g5t = W.gamma_fit(S5, "kid", 44, 5), W.gamma_fit(S5, "twin", 44, 5)
check("5а малыш: годных пар 2 (третья без сдвига) — γ = 0, а не None и не nan", g5k["gamma"] is not None and abs(g5k["gamma"]) < 1e-9, str(g5k["gamma"]))
check("5б близнец: сдвиг вдоль одного направления ∝ Δt — γ = 1 по его собственным весам", g5t["gamma"] is not None and abs(g5t["gamma"] - 1) < 1e-9, str(g5t["gamma"]))
P2 = {k: P1[k] + (rng.normal(size=P1[k].shape) if k == "Wz" else 0) for k in P1}   # третий снимок: сдвинута только Wz, U_n та же
S5c = [{"kid": {"p": P0, "t": 0}}, {"kid": {"p": P1, "t": 100}}, {"kid": {"p": P2, "t": 300}}]
g5c = W.gamma_fit(S5c, "kid", 44, 5)
nrm = lambda A, B: np.sqrt(sum(((B[k] - A[k]) ** 2).sum() for k in W.KEYS))
exp5 = (np.log(nrm(P0, P2)) - np.log(nrm(P0, P1))) / (np.log(300) - np.log(100))   # годны только (0,1) и (0,2): у (1,2) ‖ΔU_n‖ = 0
check("5в пара с ‖ΔU_n‖ = 0 исключена из обеих подгонок: γ по (0,1), (0,2); γ_Un = 0", g5c["gamma"] is not None and g5c["gamma_Un"] is not None
      and abs(g5c["gamma"] - exp5) < 1e-9 and abs(g5c["gamma_Un"]) < 1e-9, f'{g5c["gamma"]} {g5c["gamma_Un"]} ожид. {exp5}')
# 6. untrained_in возвращает H модуля и при другом H; выборки М3ф по умолчанию — 400 на задачу
K._setH(12); u = W.untrained_in(K, 40, 13, 5)
check("6а untrained_in(40, 13) при H модуля 12 — H модуля снова 12", K.H == 12 and W.dims(u) == (40, 13))
s6 = W.acc_sets_task(K, [3], 1)
check("6б наборы по умолчанию: текущая — 4 длины по 100, прежние — по 400", [len(Y) for X, Y in s6["cur3"]] == [100] * 4 and all(len(s6[f"old{f}"][0][1]) == 400 for f in range(24)))
# 7. Лестница: копия — перестановка (не инволюция) и знаки, шум σ·(ст. откл. матрицы); почти постоянные нейроны — не живые
K._setH(9); n7 = gru.GRU(np.random.default_rng(7)); p7a = {k: np.array(v) for k, v in n7.p.items()}
for k in ("Wz", "Wr", "Wn"): p7a[k] = (3 * p7a[k]).astype(np.float32)
p7 = {k: v.copy() for k, v in p7a.items()}
for j in (0, 1, 2):   # почти постоянные: входов и выходов нет, bn = 1e-9 → активность в [0, 1e-9], ст. откл. между 0 и CONST
    for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un"): p7[k][:, j] = 0
    for k in ("Uz", "Ur", "Un", "Wo"): p7[k][j, :] = 0
    p7["bz"][j] = p7["br"][j] = 0; p7["bn"][j] = 1e-9
pr1, pr2 = W.make_probes(K, list(range(6)), 150, 11), W.make_probes(K, list(range(6)), 150, 12)
rows_a = REAL["truth_ladder"](p7a, pr1, pr2, "msb", 44, 123)
rows = REAL["truth_ladder"](p7, pr1, pr2, "msb", 44, 123)
r7 = np.random.default_rng([123, 77]); perm = r7.permutation(9); sign = np.where(r7.random(9) < .5, -1, 1); inv = np.argsort(perm)
q0 = wsym.transform({k: np.asarray(v, np.float64) for k, v in p7.items()}, perm, sign)
hK, _ = W.acts(p7, pr1, "msb"); ckas = []; anss = []
for s in W.LADDER_SIG:
    q = {k: (v + s * v.std() * r7.normal(size=v.shape)).astype(p7[k].dtype) for k, v in q0.items()}; ckas.append(W.cka(hK, W.acts(q, pr1, "msb")[0]))
    anss.append(float((W.acts(p7, pr2, "msb")[1] == W.acts(q, pr2, "msb")[1]).mean()))
hs = hK.std(0); hsa = W.acts(p7a, pr1, "msb")[0].std(0)
check("7а заглушки: перестановка не инволюция; без постоянных — все живые; во второй три нейрона почти постоянны (0 < ст. откл. < CONST)",
      bool(np.any(perm != inv)) and bool((hsa >= W.CONST).all()) and all(0 < hs[j] < W.CONST for j in (0, 1, 2)))
check("7б σ = 0 без постоянных: восстановлено 1 по всем нейронам (правда — π⁻¹, не π)", rows_a[0]["sigma"] == 0 and rows_a[0]["recovered"] == 1, str(rows_a[0]["recovered"]))
check("7в σ = 0 с почти постоянными: живых — 1, по всем — меньше 1 (почти постоянные сопоставлены произвольно и не считаются живыми)",
      rows[0]["recovered_live"] == 1 and rows[0]["recovered"] < 1, f"{rows[0]['recovered']}, {rows[0]['recovered_live']}")
check("7г CKA по σ — как у копии из того же потока (знаки, перестановка, шум σ·ст. откл.)", all(abs(r["cka"] - c) < 1e-12 for r, c in zip(rows, ckas)), str([round(r["cka"] - c, 6) for r, c in zip(rows, ckas)]))
check("7е совпадение ответов по σ — у зашумлённой копии на отдельных пробах (не у копии без шума)", all(abs(r["answers_agree"] - a_) < 1e-12 for r, a_ in zip(rows, anss)) and min(anss) < 1,
      str([round(r["answers_agree"] - a_, 4) for r, a_ in zip(rows, anss)]))
p7c = {k: v.copy() for k, v in p7.items()}; p7c["bn"][[0, 1, 2]] = np.float32(1e-9 * 3e-6 / max(hs[j] for j in (0, 1, 2)))   # ст. откл. ≈ 3·CONST
hsc = W.acts(p7c, pr1, "msb")[0].std(0); rows_c = REAL["truth_ladder"](p7c, pr1, pr2, "msb", 44, 123)
check("7д порог живых — ровно CONST: нейроны с CONST ≤ ст. откл. < 10·CONST живые (восстановление по живым = по всем)",
      all(W.CONST <= hsc[j] < 10 * W.CONST for j in (0, 1, 2)) and rows_c[0]["recovered"] < 1 and rows_c[0]["recovered_live"] == rows_c[0]["recovered"],
      f"ст. откл. {[float(hsc[j]) for j in (0, 1, 2)]}, {rows_c[0]['recovered']}, {rows_c[0]['recovered_live']}")
# 8. run(): тень — у A, предмет B, лестница — на малыше последнего снимка (шпионы на входах)
tmp = tempfile.mkdtemp(prefix="wdr2_")
def mk(IN, H, seed, t, fisher=False, ema=False):
    K._setH(H); n = gru.GRU(np.random.default_rng(seed)); r_ = np.random.default_rng(seed + 1)
    for k in ("Wz", "Wr", "Wn"): n.p[k] = n.p[k][:IN].copy()
    n.m = {k: (.01 * r_.normal(size=v.shape)).astype(np.float32) for k, v in n.p.items()}; n.v = {k: (1e-4 + r_.random(v.shape) * 1e-4).astype(np.float32) for k, v in n.p.items()}
    n.t = t
    if fisher: n.fisher = {k: r_.random(v.shape).astype(np.float32) for k, v in n.p.items()}; n.anchor = {k: v.copy() for k, v in n.p.items()}
    if ema: n.ema = {k: (v + .05 * r_.normal(size=v.shape)).astype(np.float32) for k, v in n.p.items()}
    return K.orient(n)
spec = [(40, 12, 10, 0, 1000, 1100), (44, 16, 20, 1, 2000, 2300), (44, 16, 30, 1, 3000, 3400)]
dirs = []
for i, (IN, Hh, day, subj, tk, tt) in enumerate(spec):
    d = os.path.join(tmp, f"s{i}"); os.makedirs(d); dirs.append(d)
    K.save(d, {"kid": mk(IN, Hh, 100 + i, tk, True, True), "twin": mk(IN, Hh, 200 + i, tt)}, {"day": day, "stage": 5, "subj": subj}, None)
seen = {"ema": [], "lad": []}
def np_spy(pa_, pb_, ema_a, *a, **k): seen["ema"].append(ema_a); return REAL["nulls_pair"](pa_, pb_, ema_a, *a, **k)
def tl_spy(p, *a, **k): seen["lad"].append(p); return REAL["truth_ladder"](p, *a, **k)
W.nulls_pair, W.truth_ladder = np_spy, tl_spy
try: o8 = W.run(dirs, K, n_probes=100, seed=44, do3f=False)
finally: W.nulls_pair, W.truth_ladder = REAL["nulls_pair"], REAL["truth_ladder"]
S8 = [W.snap(d) for d in dirs]
check("8а тень М4 — у снимка A (малыш), у близнеца тени нет", all(np.array_equal(seen["ema"][2 * i][k], W.common(S8[i]["kid"]["ema"], *W.dims(S8[i]["kid"]["p"]))[k]) for i in range(2) for k in W.KEYS) and seen["ema"][1] is None)
check("8б тип дня: предмет A и B — свои (0 → 1, 1 → 1)", [(p["subj_a"], p["subj_b"]) for p in o8["pairs"]] == [(0, 1), (1, 1)])
check("8в лестница — на весах малыша последнего снимка", len(seen["lad"]) == 1 and all(np.array_equal(seen["lad"][0][k], S8[-1]["kid"]["p"][k]) for k in W.KEYS))
shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if not FAIL else f"сбоев {len(FAIL)}: {FAIL}")
sys.exit(1 if FAIL else 0)
