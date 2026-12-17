"""Самопроверка kid/wdiary.py (WEIGHTS-01) на заглушках; положительные контроли замысла (README §4) и сверка «так же, как в X» по коду X.
Обучение — не дольше 200 шагов, только как проверка кода. Запуск: python3 kid/test_wdiary.py — последняя строка «ИТОГ: всё прошло»."""
import copy, os, sys, tempfile
os.environ.update(KID_CELL="gru", KID_ORDER="msb", KID_LEN="7")
for v in ("NOAH_SUBJ", "NOAH_GROWS", "NOAH_FINAL", "KID_TASKS", "KID_EMA", "KID_DREAMFRESH", "KID_GROW"): os.environ.pop(v, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kid2 as K
import gru, wsym
import wdiary as W

FAILS = []
def check(name, ok, info=""):
    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAILS.append(name))


def stub(seed, H, IN=44):
    K._setH(H); n = gru.GRU(np.random.default_rng(seed))
    for k in ("Wz", "Wr", "Wn"): n.p[k] = n.p[k][:IN].copy()
    n.m = {k: np.zeros_like(v) for k, v in n.p.items()}; n.v = {k: np.zeros_like(v) for k, v in n.p.items()}
    return K.orient(n)


def train(n, steps, seed, codes, lr=1e-2, ewc=0.):
    IN, H = W.dims(n.p); K._setH(H); r = np.random.default_rng(seed)
    for _ in range(steps):
        X, Y = K.batch(r, list(r.choice(codes, 16))); n.step(np.ascontiguousarray(X[:, :, :IN]), Y, np.ones(len(Y), np.float32), lr, ewc)
    return n


def gauge_shift(p, rng, IN):
    q = {k: np.array(v, np.float64) for k, v in p.items()}; H = q["Uz"].shape[0]
    for g in W.GATES:
        for lo, hi in wsym.blocks(IN):
            c = rng.normal(size=H); q["W" + g][lo:hi] += c; q["b" + g] -= c
    q["Wo"] += rng.normal(size=(H, 1)); q["bo"] += rng.normal()
    return q


# 1. Прямой проход = kid/gru.py (с ориентацией kid2.orient) бит в бит
n = train(stub(1, 12), 30, 2, list(range(6)))
X, _ = K.batch(np.random.default_rng(3), [0, 1, 2, 3] * 10, nd=5)
(cache, hT), Pref = n.fwd(X); Pm, hs = W.fwd(n.p, X, "msb", keep=True)
check("1а fwd(msb) = GRU.fwd через orient, бит в бит", np.array_equal(Pref, Pm) and np.array_equal(hT, hs[-1]))
check("1б fwd(lsb) = GRU.fwd без обёртки", np.array_equal(gru.GRU.fwd(n, X)[1], W.fwd(n.p, X, "lsb")[0]))
check("1в msb ≠ lsb на одних входах (ориентация что-то значит)", not np.array_equal(W.fwd(n.p, X, "msb")[0], W.fwd(n.p, X, "lsb")[0]))

# 2. Снимок читается так, как его пишет kid2.save
tmp = tempfile.mkdtemp(prefix="wdiary_")
nk = train(stub(4, 12), 20, 5, list(range(6))); nt = train(stub(4, 12), 25, 6, list(range(6)))  # t близнеца ≠ t малыша
K._setH(12); mem = [K.batch(np.random.default_rng(7 + i), [0, 1] * 8) for i in range(50)]; mem = [(np.ascontiguousarray(X[:, :, :44]), Y) for X, Y in mem]
nk.consolidate(mem, np.random.default_rng(8)); nk.ema = {k: v * 1.1 for k, v in nk.p.items()}
K.save(tmp, {"kid": nk, "twin": nt}, {"day": 1, "stage": 5, "subj": 0}, None)
s = W.snap(tmp)
ok = all(np.array_equal(s["kid"]["p"][k], nk.p[k]) and np.array_equal(s["kid"]["m"][k], nk.m[k]) and np.array_equal(s["kid"]["v"][k], nk.v[k])
         and np.array_equal(s["kid"]["F"][k], nk.fisher[k]) and np.array_equal(s["kid"]["A"][k], nk.anchor[k]) and np.array_equal(s["kid"]["ema"][k], nk.ema[k]) for k in W.KEYS)
check("2 snap читает p, m, v, F, A, ema, t как их пишет kid2.save", ok and s["kid"]["t"] == nk.t and s["twin"]["t"] == nt.t != nk.t and "F" not in s["twin"])

# 3. М2: калибровочная доля
rng = np.random.default_rng(9); pa = W.common(n.p, 44, 12)
pb = gauge_shift(pa, rng, 44); r = W.gauge_share(W.sub(pb, pa), 44)
check("3а чистый калибровочный сдвиг → доля 1", abs(r["share_S"] - 1) < 1e-12 and abs(r["share_all"] - 1) < 1e-12, f"{r}")
Xg, Yg = K.batch(np.random.default_rng(10), [0, 1, 2] * 8); K._setH(12)
g, _ = n.grads(np.ascontiguousarray(Xg), Yg, np.ones(len(Yg), np.float32)); D = {k: -0.01 * np.asarray(g[k], np.float64) for k in W.KEYS}
r = W.gauge_share(D, 44)
check("3б шаг градиента (с обрезкой) ортогонален калибровке → доля ≈ 0", r["share_S"] < 1e-9, f"{r['share_S']:.2e}")
na = train(stub(11, 12), 0, 0, [0]); p0 = {k: v.copy() for k, v in na.p.items()}; train(na, 5, 12, list(range(6)))
r_adam = W.gauge_share(W.sub(W.common(na.p, 44, 12), W.common(p0, 44, 12)), 44)
check("3в шаги Adam ломают калибровку → доля > 1e-4", r_adam["share_S"] > 1e-4, f"{r_adam['share_S']:.4f}")
# независимая проверка: явный базис калибровочных направлений и проекция наименьшими квадратами
H3 = 3; keys = W.GKEYS
def flat(d): return np.concatenate([np.asarray(d[k], np.float64).ravel() for k in keys])
shp = {"Wz": (44, H3), "bz": (H3,), "Wr": (44, H3), "br": (H3,), "Wn": (44, H3), "bn": (H3,), "Wo": (H3, 10), "bo": (10,)}
cols = []
for gg in W.GATES:
    for lo, hi in wsym.blocks(44):
        for i in range(H3):
            e = {k: np.zeros(v) for k, v in shp.items()}; e["W" + gg][lo:hi, i] = 1; e["b" + gg][i] = -1; cols.append(flat(e))
for i in range(H3):
    e = {k: np.zeros(v) for k, v in shp.items()}; e["Wo"][i] = 1; cols.append(flat(e))
e = {k: np.zeros(v) for k, v in shp.items()}; e["bo"][:] = 1; cols.append(flat(e)); E = np.stack(cols, 1)
check("3г число калибровочных направлений 10H + 1 и они независимы", E.shape[1] == 10 * H3 + 1 and np.linalg.matrix_rank(E) == 10 * H3 + 1)
Dr = {k: rng.normal(size=v) for k, v in shp.items()}; Dr.update({k: np.zeros((H3, H3)) for k in ("Uz", "Ur", "Un")})
x = flat(Dr); coef, *_ = np.linalg.lstsq(E, x, rcond=None); proj = E @ coef
r = W.gauge_share(Dr, 44)
check("3д доля = ‖проекция наименьшими квадратами‖² / ‖Δ‖² (второй способ)", abs(r["share_S"] - (proj ** 2).sum() / (x ** 2).sum()) < 1e-12, f"{r['share_S']:.6f} против {(proj ** 2).sum() / (x ** 2).sum():.6f}")

# 4. М3: ΔU известного ранга
rk = np.random.default_rng(13); Dk = rk.normal(size=(30, 3)) @ rk.normal(size=(3, 30)); lr_ = W.lowrank(Dk)
check("4 ΔU ранга 3 → три ненулевых σ, эфф. ранг ≤ 3, доля 10 верхних = 1", lr_["sv_head"][3] < 1e-9 * lr_["sv_head"][0] and lr_["eff_rank"] <= 3 + 1e-9 and abs(lr_["top10"] - 1) < 1e-12, f"{lr_['eff_rank']:.3f}")
g3 = W.lowrank(np.random.default_rng(14).normal(size=(200, 200)))
check("4б гауссова 200 × 200 → эфф. ранг около H/2", 80 < g3["eff_rank"] < 120, f"{g3['eff_rank']:.1f}")

# 5. М3ф: B = A + ΔU ранга 2 (все три ворот) → при R ≥ 2 точность B держится
A5 = train(stub(15, 16), 60, 16, list(range(4))); pa5 = W.common(A5.p, 44, 16); pb5 = {k: np.array(v) for k, v in A5.p.items()}
r5 = np.random.default_rng(17)
for gg in W.GATES: pb5["U" + gg] = (pb5["U" + gg] + 2 * r5.normal(size=(16, 2)) @ r5.normal(size=(2, 16)) / 4).astype(np.float32)
S5 = {"cur": [K.batch(r5, [f] * 100, nd=d) for f in (0, 1) for d in (4, 5)], "old": [K.batch(r5, [f] * 60, nd=10) for f in range(3)]}
r5c = copy.deepcopy(r5); o5 = W.m3f(pa5, pb5, S5, "msb", r5)
rows = {x["R"]: x for x in o5["rows"]}
check("5а R ≥ 2 восстанавливает B: точность в пределах 0,01", all(rows[R]["holds"] for R in W.RANKS if R >= 2), f"ранг {o5['func_rank']}")
check("5б функциональный ранг ≤ 2", o5["func_rank"] != "> 64" and o5["func_rank"] <= 2)
check("5в при R = 0 (U как у A) сеть другая: точность сдвинута", any(abs(rows[0][k] - o5["base"][k]) > 0 for k in o5["base"]), f"{rows[0]} против {o5['base']}")

# 6. М9 и М10: переставленная со сменой знаков и калибровочным сдвигом копия
pk = {k: np.array(v) for k, v in nk.p.items()}; H6 = 12; r6 = np.random.default_rng(18)
perm = r6.permutation(H6); sign = r6.choice([-1, 1], H6)
pt = wsym.transform(pk, perm, sign); pt = {k: v.astype(np.float32) for k, v in gauge_shift(pt, r6, 44).items()}
pr = W.make_probes(K, list(range(6)), 400, 19)
hK, aK = W.acts(pk, pr, "msb"); hT, aT = W.acts(pt, pr, "msb"); hU, _ = W.acts(W.untrained(K, 44, 12, 20), pr, "msb")
r6c = copy.deepcopy(r6); res, m, sg = W.m9(hK, hT, hU, aK, aT, [(0, 6), (6, 12)], r6)
inv, _ = wsym.inverse(perm, sign)
check("6а М9 находит перестановку (нейрон i малыша ↔ нейрон inv[i] копии)", np.array_equal(m, inv))
check("6б знаки пар = знаки перестановки", np.array_equal(sg, sign[inv]))
check("6в ответы копии совпадают с ответами", res["answers_agree"] == 1.0, f"{res['answers_agree']}")
r10 = W.m10(pk, pt, m, sg, 44)
check("6г М10: после выравнивания и калибровки расстояние ≈ 0, сырое — нет", r10["aligned_fixed"] < 1e-5 and r10["raw"] > .1, f"{r10}")
res2, m2_, _ = W.m9(hK, hK, hU, aK, aK, [(0, 6), (6, 12)], r6)
check("6д малыш сам с собой: все пары тождественны, М10 = 0", all(v == 1 for v in res2["ident_by_block"].values()) and W.m10(pk, pk, m2_, np.ones(12, int), 44)["aligned_fixed"] == 0)

# 7. М8: сеть сама с собой и против необученной
o8 = W.m8(hK, hK, hU)
check("7а одна сеть: ρ нейрона с собой 1, все пары тождественны, CKA 1", o8["next"]["self_rho"]["q10"] > 1 - 1e-9 and o8["next"]["ident"] == 1 and abs(o8["next"]["cka_all"] - 1) < 1e-9)
check("7б против необученной: тождественных пар мало", o8["untrained"]["ident"] < .5, f"{o8['untrained']['ident']}")

# 8. М4: направление Adam — как шаг kid2.RNN.step
n8 = train(stub(21, 12), 10, 22, list(range(6))); p0 = {k: v.copy() for k, v in n8.p.items()}; train(n8, 1, 23, list(range(6)), lr=1e-3)
a8 = W.adam_dir(n8.m, n8.v, n8.t)
ok = all(np.allclose(np.asarray(n8.p[k], np.float64) - p0[k], -1e-3 * a8[k], rtol=1e-3, atol=1e-7) for k in W.KEYS)
check("8а a = m̂/(√v̂ + ε): шаг kid2.RNN.step = −lr·a", ok)
a8c = W.common(a8, 44, 12)
sa = W.sign_agree(a8c, {k: -0.1 * a8c[k] for k in W.KEYS})
check("8б сдвиг ровно по −a → совпадение знака 1", sa["agree"] == 1.0 and sa["agree_w"] == 1.0)
rr = np.random.default_rng(24); sr = W.sign_agree(a8c, {k: rr.normal(size=np.shape(a8c[k])) for k in W.KEYS})
check("8в независимый сдвиг → совпадение около 0,5", abs(sr["agree"] - .5) < .05, f"{sr['agree']:.3f}")
mm = W.m4(n8.m, n8.v, n8.t, 44, 12, {k: -0.1 * a8c[k] for k in W.KEYS}, rr)
check("8г контроль m4: перемешанная a — около 0,5, предсказание — 1", mm["pred"]["agree"] == 1.0 and abs(mm["shuffled"]["agree"] - .5) < .1, f"{mm['shuffled']['agree']:.3f}")

# 9. М6: Фишер по пробам = kid2.RNN.consolidate на тех же пачках; знак связи F и |Δ|
n9 = train(stub(25, 12), 20, 26, list(range(6))); n9.fisher = None
fb = W.fisher_batches(K, np.random.default_rng(27), [0, 1, 2], nb=40, bs=8)
mine = W.probe_fisher(n9.p, K, fb)
idx = np.random.default_rng(28).choice(1000, 1000, replace=False)[:1000:25]
mem9 = [(np.ascontiguousarray(fb[0][0][:, :, :44]), fb[0][1])] * 1000
for j, i in enumerate(idx): mem9[i] = (np.ascontiguousarray(fb[j][0][:, :, :44]), fb[j][1])
K._setH(12); n9.consolidate(mem9, np.random.default_rng(28))
check("9а Фишер по пробам = consolidate на тех же 40 пачках", all(np.allclose(mine[k], n9.fisher[k], rtol=1e-4, atol=1e-12) for k in W.KEYS))
r9 = np.random.default_rng(29); F9 = {k: r9.exponential(size=np.shape(pa[k])) for k in W.KEYS}
D9 = {k: r9.normal(size=np.shape(pa[k])) / (1 + 10 * F9[k]) for k in W.KEYS}; o6 = W.m6(F9, D9)
check("9б важные координаты стоят → ρ < 0 и S_F < 1", o6["spearman_F_absD"] < -.3 and o6["S_F"] < 1, f"{o6}")
o6b = W.m6(F9, {k: r9.normal(size=np.shape(pa[k])) for k in W.KEYS})
check("9в независимый сдвиг → S_F около 1", abs(o6b["S_F"] - 1) < .2 and abs(o6b["spearman_F_absD"]) < .1, f"{o6b}")
check("9г ранги как scipy (средние для равных)", np.array_equal(W.rankdata([3, 1, 3, 2]), np.array([3.5, 1, 3.5, 2])))

# 10. М5: блуждание и постоянное направление
r10_ = np.random.default_rng(30); G1 = {k: r10_.normal(size=np.shape(pa[k])) for k in W.KEYS}; G2 = {k: r10_.normal(size=np.shape(pa[k])) for k in W.KEYS}
pb10 = {k: pa[k] + G1[k] for k in W.KEYS}; pc10 = {k: pb10[k] + G2[k] for k in W.KEYS}
o10 = W.m5(pa, pb10, pc10, 44)
check("10а блуждание → |cos| всех весов < 3/√N", abs(o10["all_raw"]) < 3 / np.sqrt(sum(np.size(pa[k]) for k in W.KEYS)), f"{o10['all_raw']:.4f}")
o10b = W.m5(pa, pb10, {k: pb10[k] + G1[k] for k in W.KEYS}, 44)
check("10б постоянное направление → cos 1", abs(o10b["all_raw"] - 1) < 1e-12)

# 11. М1 по нейронам: каждый параметр учтён как надо; калибровка не видна после gauge_fix
r11 = np.random.default_rng(31); Dn = {k: r11.normal(size=np.shape(pa[k])) for k in W.KEYS}; pb11 = {k: pa[k] + Dn[k] for k in W.KEYS}
dn, _ = W.neuron_move(pa, pb11)
want = sum((Dn["W" + gg] ** 2).sum() + (Dn["b" + gg] ** 2).sum() + 2 * (Dn["U" + gg] ** 2).sum() - (np.diag(Dn["U" + gg]) ** 2).sum() for gg in W.GATES) + (Dn["Wo"] ** 2).sum()
check("11а Σ_j ‖Δθ_j‖² = W + b + 2·U вне диагонали + диагональ U + W_o", abs((dn ** 2).sum() - want) < 1e-8 * want)
Dl = {k: np.zeros(np.shape(pa[k])) for k in W.KEYS}; Dl["Wz"][:, 5] = 1.; dl, _ = W.neuron_move(pa, {k: pa[k] + Dl[k] for k in W.KEYS})
check("11б сдвиг входов нейрона 5 двигает только его", dl[5] > 0 and np.count_nonzero(dl) == 1)
o11 = W.m1(pa, gauge_shift(pa, r11, 44), 44, [(0, 12)])
check("11в чистая калибровка: сырой сдвиг > 0, после gauge_fix — 0", o11["all_raw"] > .01 and o11["all_fixed"] < 1e-12, f"{o11['all_raw']:.3f}, {o11['all_fixed']:.1e}")

# 12. Вся цепочка: рост входа и нейронов, снимок-копия с калибровочным сдвигом малыша
def grow_to(nn, IN, H, seed):
    rg = np.random.default_rng(seed); IN0, H0 = W.dims(nn.p); K._setH(H); m_ = gru.GRU(rg)
    for d in ("p", "m", "v"):
        src = getattr(nn, d); dst = {k: np.array(v) for k, v in (m_.p if d == "p" else {k: np.zeros_like(v) for k, v in m_.p.items()}).items()}
        for k in W.KEYS:
            a = src[k]
            if k[0] == "W" and k != "Wo": dst[k] = dst[k][:IN]; dst[k][:IN0, :H0] = a
            elif k[0] == "U": dst[k][:H0, :H0] = a
            elif k == "Wo": dst[k][:H0] = a; dst[k][H0:] = 0 if d == "p" else dst[k][H0:]
            elif k == "bo": dst[k] = a.copy()
            else: dst[k][:H0] = a
        setattr(m_, d, dst)
    m_.t = nn.t
    return K.orient(m_)
dirs = [tempfile.mkdtemp(prefix=f"wd{i}_") for i in range(3)]
k1 = train(stub(32, 12, 40), 40, 33, list(range(6))); t1 = train(stub(32, 12, 40), 40, 34, list(range(6)))
K._setH(12); mem1 = [(np.ascontiguousarray(X[:, :, :40]), Y) for X, Y in (K.batch(np.random.default_rng(35 + i), [0, 1, 2] * 4) for i in range(50))]
k1.consolidate(mem1, np.random.default_rng(36))
K.save(dirs[0], {"kid": k1, "twin": t1}, {"day": 10, "stage": 5, "subj": 0}, None)
k2 = train(grow_to(k1, 44, 16, 37), 40, 38, list(range(8))); t2 = train(grow_to(t1, 44, 16, 39), 40, 40, list(range(8)))
K._setH(16); mem2 = [(np.ascontiguousarray(X[:, :, :44]), Y) for X, Y in (K.batch(np.random.default_rng(41 + i), [0, 1, 2] * 4) for i in range(50))]
k2.fisher = None; k2.consolidate(mem2, np.random.default_rng(42))
K.save(dirs[1], {"kid": k2, "twin": t2}, {"day": 20, "stage": 7, "subj": 0}, None)
k3p = {k: v.astype(np.float32) for k, v in gauge_shift(k2.p, np.random.default_rng(43), 44).items()}
k3 = K.orient(gru.GRU(np.random.default_rng(0))); k3.p = k3p; k3.m, k3.v, k3.t = k2.m, k2.v, k2.t; k3.fisher, k3.anchor = k2.fisher, k2.anchor
K.save(dirs[2], {"kid": k3, "twin": t2}, {"day": 30, "stage": 7, "subj": 0}, None)
out = W.run(dirs, K, n_probes=200, seed=44)
check("12а цепочка: 3 снимка, 2 пары, 1 тройка, 3 дня малыш↔близнец", (len(out["chain"]), len(out["pairs"]), len(out["triples"]), len(out["same_day"])) == (3, 2, 1, 3))
check("12б общий блок первой пары — IN 40, H 12; рост записан", [c["IN"] for c in out["chain"]] == [40, 44, 44] and [c["H"] for c in out["chain"]] == [12, 16, 16])
pk2 = out["pairs"][1]["kid"]
check("12в пара «калибровочный сдвиг»: М2 = 1, после gauge_fix сдвига нет", abs(pk2["m2"]["share_S"] - 1) < 1e-6 and pk2["m1"]["all_fixed"] < 1e-6, f"{pk2['m2']['share_S']}, {pk2['m1']['all_fixed']:.1e}")
check("12г та же пара: функция та же — нейроны тождественны себе (М8)", pk2["m8"]["next"]["ident"] == 1 and pk2["m8"]["next"]["self_rho"]["q10"] > 1 - 1e-5)
check("12д та же пара: М3ф — ранг 0 (U не менялся)", pk2["m3f"]["func_rank"] == 0)
check("12е близнец пары 2 не двигался: М1 = 0", out["pairs"][1]["twin"]["m1"]["all_raw"] == 0)
check("12ж Фишер EWC есть только у малыша", "ewc_F" in out["pairs"][0]["kid"]["m6"] and "ewc_F" not in out["pairs"][0]["twin"]["m6"])
check("12з блоки роста по цепочке: 0–11 и 12–15", list(out["same_day"][1]["m9"]["ident_by_block"]) == ["0-11", "12-15"])

# 13. Усиление после моих мутантов (kid/wdiary.py: 75 мутантов, до усиления живых 47). Каждая проверка — второй способ (своя формула,
# scipy) или шпион за тем, какие входы run() берёт для пары A → B (снимок, зерно, форма)
_, an11 = W.neuron_move(pa, pb11)
wantA = sum((pa["W" + gg] ** 2).sum() + (pa["b" + gg] ** 2).sum() + 2 * (pa["U" + gg] ** 2).sum() - (np.diag(pa["U" + gg]) ** 2).sum() for gg in W.GATES) + (pa["Wo"] ** 2).sum()
check("13а М1: Σ_j ‖θ_j^A‖² — то же тождество, что 11а", abs((an11 ** 2).sum() - wantA) < 1e-8 * wantA)
o13 = W.m1(pa, pb11, 44, [(0, 5), (5, 12)]); rr13 = dn / an11; nr = o13["neuron_rel"]
check("13б М1 по нейронам: ‖Δθ_j‖/‖θ_j^A‖ по блокам роста (n, среднее, медиана — второй способ)",
      nr["0-4"]["n"] == 5 and nr["5-11"]["n"] == 7 and abs(nr["0-4"]["mean"] - rr13[:5].mean()) < 1e-12 and abs(nr["5-11"]["q50"] - np.median(rr13[5:])) < 1e-12)
nrm = lambda d: np.sqrt(sum((np.asarray(d[k], np.float64) ** 2).sum() for k in W.KEYS))
check("13в М1 сырой: ‖Δ‖/‖θ_A‖ всего и по матрицам",
      abs(o13["all_raw"] - nrm(W.sub(pb11, pa)) / nrm(pa)) < 1e-12 and all(abs(o13["raw"][k] - np.linalg.norm(pb11[k] - pa[k]) / np.linalg.norm(pa[k])) < 1e-12 for k in W.KEYS))
check("13г М1 по матрицам после калибровки: чистый сдвиг → 0 у каждой, сырой у W_z > 0", all(v < 1e-9 for v in o11["fixed"].values()) and o11["raw"]["Wz"] > .01, f"{max(o11['fixed'].values()):.1e}")
Du = dict(Dr); Du.update({k: rng.normal(size=(H3, H3)) for k in ("Uz", "Ur", "Un")}); ru = W.gauge_share(Du, 44); r3d = W.gauge_share(Dr, 44)
nS = sum((Du[k] ** 2).sum() for k in W.GKEYS); nA = sum((Du[k] ** 2).sum() for k in W.KEYS)
check("13д М2: share_all·‖Δ‖² = share_S·‖Δ_S‖²; U в share_S не входит", abs(ru["share_all"] * nA - ru["share_S"] * nS) < 1e-9 * nS and abs(ru["share_S"] - r3d["share_S"]) < 1e-12 and ru["share_all"] < ru["share_S"])
G30 = np.random.default_rng(45).normal(size=(30, 30)); s30 = np.linalg.svd(G30, compute_uv=False) ** 2
check("13е М3: доля 10 верхних σ² — второй способ", abs(W.lowrank(G30)["top10"] - s30[:10].sum() / s30.sum()) < 1e-12)
pbU = {k: v.copy() for k, v in pa.items()}
for gg in W.GATES: pbU["U" + gg] = pa["U" + gg] + rk.normal(size=(12, 2)) @ rk.normal(size=(2, 12))
o3 = W.m3(pa, pbU, np.random.default_rng(46))
check("13ж М3 на ΔU ранга 2: эфф. ранг ≤ 2; перемешанная и гауссова — выше 3",
      all(o3[gg]["delta"]["eff_rank"] is not None and o3[gg]["delta"]["eff_rank"] <= 2 + 1e-9 and o3[gg]["shuffled"]["eff_rank"] > 3 and o3[gg]["gauss"]["eff_rank"] > 3 for gg in W.GATES))
r13 = np.random.default_rng(47)
gpn = lambda p: {k: v + .1 * r13.normal(size=np.shape(v)) for k, v in gauge_shift(p, np.random.default_rng(49), 44).items()}  # один и тот же калибровочный сдвиг + свой малый шум
pbG = gpn(pa); pcG = gpn(pbG); o5g = W.m5(pa, pbG, pcG, 44)
check("13з М5: общий калибровочный сдвиг двух шагов — сырой косинус > 0,9, после калибровки |cos| < 0,2 (всё и W_z)",
      o5g["all_raw"] > .9 and abs(o5g["all_fixed"]) < .2 and o5g["raw"]["Wz"] > .9 and abs(o5g["fixed"]["Wz"]) < .2, f"{o5g['all_raw']:.3f}, {o5g['all_fixed']:.3f}")
check("13и М5: уровень блуждания 2/√N по матрицам", all(abs(o10["chance_2_over_sqrtN"][k] - 2 / np.sqrt(np.size(pa[k]))) < 1e-15 for k in W.KEYS))
o7 = W.m7(pa, [(0, 5), (5, 12)])
check("13к М7: нормы матриц и блоки U_n (квадрат блока)", abs(o7["Un_by_block"]["5-11"] - np.linalg.norm(pa["Un"][5:12, 5:12])) < 1e-12 and abs(o7["all"]["Wz"] - np.linalg.norm(pa["Wz"])) < 1e-12)
aw = {k: np.zeros(np.shape(pa[k])) for k in W.KEYS}; Dw = {k: np.zeros(np.shape(pa[k])) for k in W.KEYS}
aw["Wz"][0, 0], Dw["Wz"][0, 0] = 1., -10.; aw["Wz"][0, 1], Dw["Wz"][0, 1] = 1., 1.; aw["Wz"][0, 2], Dw["Wz"][0, 2] = 0., 5.
sw = W.sign_agree(aw, Dw)
check("13л М4: совпадение знака — только a ≠ 0 и Δ ≠ 0, вес |Δ|", sw["n"] == 2 and sw["agree"] == .5 and abs(sw["agree_w"] - 10 / 11) < 1e-12, f"{sw}")
aa = W.common(W.adam_dir(n8.m, n8.v, n8.t), 44, 12); fr = np.concatenate([np.abs(aa[k]).ravel() for k in W.KEYS])
check("13м М4: доля |a| > 0,5 — второй способ (и она не 0 и не 1)", abs(mm["frac_abs_gt_0.5"] - (fr > .5).mean()) < 1e-12 and 0 < (fr > .5).mean() < 1 and (fr > .5).mean() != (fr > 1).mean(), f"{(fr > .5).mean():.3f}")
from scipy.stats import spearmanr
xs = np.random.default_rng(50).integers(0, 5, 200).astype(float); ys = xs + np.random.default_rng(51).normal(size=200)
check("13н Спирмен = scipy.stats.spearmanr (с равными)", abs(W.spearman(xs, ys) - spearmanr(xs, ys)[0]) < 1e-12)
f_ = np.concatenate([F9[k].ravel() for k in W.KEYS]); d_ = np.concatenate([(D9[k] ** 2).ravel() for k in W.KEYS])
check("13о М6: S_F = (ΣF·Δ²/ΣF)/(ΣΔ²/N) — второй способ", abs(o6["S_F"] - (f_ @ d_ / f_.sum()) / d_.mean()) < 1e-9)
fbd = W.fisher_batches(K, np.random.default_rng(52), [0, 1])
check("13п Фишер: по умолчанию 40 пачек по 32 (consolidate и пачка kid2.B)", len(fbd) == 40 and all(X.shape[1] == 32 for X, _ in fbd) and K.B == 32)
pr13 = W.make_probes(K, list(range(6)), 2000, 53); L13 = sorted({X.shape[0] for X in pr13})
check("13р пробы: 2000 последовательностей, длины 1–7", sum(X.shape[1] for X in pr13) == 2000 and L13 == list(range(1, 8)), f"{L13}")
S13 = W.acc_sets(K, [3, 4], 54); code = lambda X: sorted(set(np.flatnonzero(X[0, :, 20:].sum(0))))
check("13с наборы М3ф: текущий — длины 4–7 по 100 на задачу, прежние — коды 0–23 на 10 цифрах по 150",
      [(code(X), X.shape[0], X.shape[1]) for X, _ in S13["cur"]] == [([f], d, 100) for f in (3, 4) for d in range(4, 8)]
      and [(code(X), X.shape[0], X.shape[1]) for X, _ in S13["old"]] == [([f], 10, 150) for f in range(24)])
seq = iter([{"cur": .5, "old": .5}, {"cur": .515, "old": .5}, {"cur": .51, "old": .5}] + [{"cur": .5, "old": .5}] * 6 + [{"cur": .1, "old": .1}])
o_acc = W.accs; W.accs = lambda p, S, order: next(seq)
try: o13t = W.m3f(pa5, pb5, S5, "msb", np.random.default_rng(55))
finally: W.accs = o_acc
check("13т М3ф: держит при |Δacc| ≤ 0,01 (0,51 — держит, 0,515 — нет), ранг — первый держащий (подменённая точность)",
      o13t["func_rank"] == 1 and [x["holds"] for x in o13t["rows"]] == [False] + [True] * 7 and o13t["shuffled_full"] == {"cur": .1, "old": .1})
D5 = {gg: np.asarray(pb5["U" + gg][:16, :16], np.float64) - pa5["U" + gg] for gg in W.GATES}
sh5 = W.accs(W.with_U(pb5, pa5, {gg: pa5["U" + gg] + r5c.permutation(D5[gg].ravel()).reshape(16, 16) for gg in W.GATES}), S5, "msb")
check("13у М3ф: контроль — ΔU с перемешанными элементами (то же зерно, второй способ)", sh5 == o5["shuffled_full"] and sh5 != o5["base"], f"{sh5} против {o5['base']}")
newU = {gg: np.full((16, 16), float(i + 1)) for i, gg in enumerate(W.GATES)}; q13 = W.with_U(pb5, pa5, newU)
check("13ф М3ф: with_U меняет общий блок U всех трёх ворот, остальное — как у B, B не тронут",
      all(np.array_equal(q13["U" + gg][:16, :16], newU[gg].astype(np.float32)) for gg in W.GATES) and all(np.array_equal(q13[k], pb5[k]) for k in W.KEYS if k[0] != "U")
      and not any(np.array_equal(pb5["U" + gg], q13["U" + gg]) for gg in W.GATES))
Ac = np.random.default_rng(56).normal(size=(50, 3)); Ac[:, 1] = 2.; Cc = W.corr(Ac, Ac)
check("13х корреляция: у постоянного нейрона — 0, без nan", np.isfinite(Cc).all() and (Cc[1] == 0).all() and (Cc[:, 1] == 0).all())
Ac2 = Ac.copy(); Ac2[:, 1] = .1 + 1e-9 * np.random.default_rng(62).normal(size=50); Ac2[:, 2] = Ac[:, 0] + 1e-3 * np.random.default_rng(63).normal(size=50)
Cc2 = W.corr(Ac2, Ac2); o8c = W.m8(Ac2, Ac2, Ac2)  # без точных копий столбцов: у копий сопоставление — ничья
check("13х2 почти постоянный нейрон (ст. откл. 1e-9) — 0; нейрон со ст. откл. 1e-3 — нет; счёт постоянных и живые пары в М8",
      (Cc2[1] == 0).all() and (Cc2[:, 1] == 0).all() and abs(Cc2[2, 0]) > .99 and o8c["const_A"] == 1 and o8c["next"]["n_live"] == 2 and o8c["next"]["ident_live"] == 1.0)
hA14 = Ac2.copy(); hA14[:, 1] = np.random.default_rng(64).normal(size=50); o8d = W.m8(hA14, Ac2, Ac2)
check("13х3 М8: пара, где постоянен только нейрон B, — не живая; постоянные B считаются", o8d["next"]["n_live"] == 2 and o8d["const_A"] == 0 and o8d["const_B"] == 1, f"{o8d['next']['n_live']}")
Xa = np.random.default_rng(57).normal(size=(80, 5)); Xb = Xa @ np.random.default_rng(58).normal(size=(5, 4)) + np.random.default_rng(59).normal(size=(80, 4))
def cka2(A, B):
    A = A - A.mean(0); B = B - B.mean(0); K1, L1 = A @ A.T, B @ B.T
    return (K1 * L1).sum() / np.sqrt((K1 * K1).sum() * (L1 * L1).sum())
check("13ц CKA = линейная CKA через матрицы Грама (второй способ); сдвиг на константу её не меняет",
      abs(W.cka(Xa, Xb) - cka2(Xa, Xb)) < 1e-12 and abs(W.cka(Xa, Xb + 3) - cka2(Xa, Xb)) < 1e-12)
sc13 = np.linspace(.1, 2, 12)
hB13 = np.concatenate([hK + np.random.default_rng(60).normal(size=hK.shape) * hK.std(0) * sc13, np.random.default_rng(61).normal(size=(hK.shape[0], 4))], 1)
o13c = W.m8(hK, hB13, hU); dd = np.diag(W.corr(hK, hB13[:, :12]))
check("13ч М8: CKA общего блока — по первым H_A нейронам B; доля ρ ≥ 0,9 — второй способ",
      abs(o13c["next"]["cka_common"] - cka2(hK, hB13[:, :12])) < 1e-9 and abs(o13c["next"]["cka_all"] - o13c["next"]["cka_common"]) > 1e-6
      and o13c["next"]["frac_rho_ge_0.9"] == float((dd >= .9).mean()) and 0 < (dd >= .9).mean() < (dd >= .5).mean(), f"{(dd >= .9).mean():.3f}, {(dd >= .5).mean():.3f}")
rp6 = r6c.permutation(12); C6 = W.corr(hK, hT)
check("13ш М9: контроль — случайная перестановка того же зерна (второй способ)", abs(res["random_perm_abs_rho"]["q50"] - np.median(np.abs(C6[np.arange(12), rp6]))) < 1e-12)
check("13щ М10: без перестановки — далеко; сырое — ‖близнец − малыш‖/‖малыш‖ (второй способ)",
      r10["fixed_noperm"] > .1 and abs(r10["raw"] - nrm(W.sub({k: np.float64(pt[k]) for k in W.KEYS}, {k: np.float64(pk[k]) for k in W.KEYS})) / nrm(pk)) < 1e-9)
check("13ы открытые задачи — коды 0…min(ступень, F − 1)", W.open_codes({"stage": 5}, 20) == list(range(6)) and W.open_codes({"stage": 30}, 24) == list(range(24)))
check("13э текущий предмет: предмет k — его коды; без предмета — матрицы 24–28 или все 24",
      W.cur_codes({"subj": 1}, 35) == list(range(29, 35)) and W.cur_codes({"subj": 2}, 41) == list(range(35, 41)) and W.cur_codes({"subj": 3}, 46) == list(range(41, 46))
      and W.cur_codes({}, 29) == list(range(24, 29)) and W.cur_codes({"subj": 0}, 24) == list(range(24)))
check("13ю общий блок — копия в float64 (f64=False — dtype снимка)", W.common(n.p, 44, 12)["Wz"].dtype == np.float64 and W.common(n.p, 44, 12, f64=False)["Wz"].dtype == np.float32)
calls = {"probes": [], "open": [], "cur": [], "untr": [], "pf": [], "m4": []}
orig = {f: getattr(W, f) for f in ("make_probes", "open_codes", "cur_codes", "untrained_in", "probe_fisher", "m4")}  # необученная — untrained_in (р1 № 14а)
W.make_probes = lambda K_, codes, n_, seed: (calls["probes"].append((list(codes), n_, seed)), orig["make_probes"](K_, codes, n_, seed))[1]
W.open_codes = lambda meta, F: (calls["open"].append((meta["day"], F)), orig["open_codes"](meta, F))[1]
W.cur_codes = lambda meta, F: (calls["cur"].append((meta["day"], F)), orig["cur_codes"](meta, F))[1]
W.untrained_in = lambda K_, IN, H, seed: (calls["untr"].append((IN, H, seed)), orig["untrained_in"](K_, IN, H, seed))[1]
W.probe_fisher = lambda p, K_, b: (calls["pf"].append(W.dims(p)), orig["probe_fisher"](p, K_, b))[1]
W.m4 = lambda m_, v, t, IN, H, D, rng_: (calls["m4"].append(t), orig["m4"](m_, v, t, IN, H, D, rng_))[1]
try: out2 = W.run(dirs, K, n_probes=100, seed=44)
finally:
    for f, v in orig.items(): setattr(W, f, v)
c6, c8 = list(range(6)), list(range(8))
check("13я шпион run(): пробы, Фишер и открытые задачи — у A; предмет М3ф — у B; необученная — форма B; зёрна по паре и дню",
      calls["open"] == [(10, 20), (10, 20), (20, 24), (20, 24), (10, 20), (10, 20), (20, 24), (20, 24), (30, 24), (30, 24)]
      and calls["cur"] == [(20, 24)] * 3 + [(30, 24)] * 3  # М3ф: общий набор и два набора по задачам (выбор и проверка ранга) — у B
      and calls["probes"] == [(c6, 100, 1044), (c8, 100, 1045), (c6, 100, 5044), (c6, 100, 7044), (c8, 100, 5045), (c8, 100, 7045), (c8, 100, 5046), (c8, 100, 7046)]
      and calls["untr"] == [(44, 16, 4044), (44, 16, 4044), (44, 16, 4045), (44, 16, 4045), (40, 12, 6044), (44, 16, 6045), (44, 16, 6046)]
      and calls["pf"] == [(40, 12), (40, 12), (44, 16), (44, 16)] and calls["m4"] == [k1.t, t1.t, k2.t, t2.t] and k1.t != k2.t, f"{calls['m4']}, {calls['untr']}")
sA, sB, sC = (W.snap(d) for d in dirs)
cA, cB, cC = (W.common(x["kid"]["p"], 40, 12) for x in (sA, sB, sC))
check("13Ё М6: Фишер EWC — у A (второй способ)", out["pairs"][0]["kid"]["m6"]["ewc_F"] == W.m6(W.common(sA["kid"]["F"], 40, 12), W.sub(cB, cA)))
cat13 = lambda d: np.concatenate([d[k].ravel() for k in W.KEYS])
check("13Ж М5 тройки: косинус Δ_AB и Δ_BC на общем блоке A (второй способ); у неподвижного близнеца — нет",
      abs(out["triples"][0]["kid"]["all_raw"] - W.cos(cat13(W.sub(cB, cA)), cat13(W.sub(cC, cB)))) < 1e-12 and out["triples"][0]["twin"]["all_raw"] is None)

# 14. Нули четвёртого пилота (WEIGHTS-01): М5⊥ — ст. откл. нуля знаков и z; М2 — 199 выборок знаков; М6 — n и z перестановки
r14 = np.random.default_rng(140); cat14 = lambda d: np.concatenate([np.asarray(d[k], np.float64).ravel() for k in W.KEYS])
G14 = {k: r14.normal(size=np.shape(pa[k])) for k in W.KEYS}; pb14 = {k: pa[k] + G14[k] for k in W.KEYS}
pc14 = {k: pb14[k] + r14.normal(size=np.shape(pa[k])) for k in W.KEYS}
o14 = W.m5_radial(pa, pb14, pc14, np.random.default_rng(141))
x14 = W.radial(cat14(G14), cat14(pa)); y14 = W.radial(cat14(W.sub(pc14, pb14)), cat14(pb14))
s14 = np.sqrt(((x14 * y14) ** 2).sum()) / (np.linalg.norm(x14) * np.linalg.norm(y14))
check("14а М5⊥: ст. откл. нуля = √(Σx²y²)/(‖x‖‖y‖), z = cos/ст. откл. (второй способ)", abs(o14["sd_signs_all"] - s14) < 1e-12 * max(s14, 1)
      and abs(o14["z_all"] - (x14 @ y14) / (np.linalg.norm(x14) * np.linalg.norm(y14)) / s14) < 1e-9, f"{o14['sd_signs_all']:.5f} {o14['z_all']:.3f}")
o14p = W.m5_radial(pa, pb14, {k: pb14[k] + G14[k] for k in W.KEYS}, np.random.default_rng(142))
check("14б положительный контроль: тот же сдвиг второй день → z ≥ 4,3", o14p["z_all"] >= 4.3, f"z {o14p['z_all']:.1f}")
zs = []
for j in range(300):
    # сдвиг дня мал против весов, как в жизни (М1: 0,13–0,27 ‖W‖); при сдвиге больше весов W_B ≈ d1, и радиальная часть второго дня
    # уносит общее с первым — cos сжимается к 0 (заглушка с шумом 1 это показала: ст. откл. z 0,20)
    rj = np.random.default_rng(1400 + j); pbj = {k: pa[k] + .01 * rj.normal(size=np.shape(pa[k])) for k in W.KEYS}
    zs.append(W.m5_radial(pa, pbj, {k: pbj[k] + .01 * rj.normal(size=np.shape(pa[k])) for k in W.KEYS}, rj)["z_all"])
zs = np.array(zs)
check("14в отрицательный контроль: 300 независимых пар → z ≥ 4,3 ни разу, ст. откл. z около 1", (zs >= 4.3).sum() == 0 and .8 < zs.std() < 1.2, f"max {zs.max():.2f}, ст. откл. {zs.std():.3f}")
mh = np.abs(r14.standard_cauchy(5000)); xh = mh * r14.normal(size=5000); yh = mh * r14.normal(size=5000)  # одни и те же координаты двигаются сильно оба дня: 1/√N здесь неверно, формула — верна
sh = np.sqrt(((xh * yh) ** 2).sum()) / (np.linalg.norm(xh) * np.linalg.norm(yh))
ch = np.array([(xh * yh * np.where(r14.random(5000) < .5, -1., 1.)).sum() for _ in range(4000)]) / (np.linalg.norm(xh) * np.linalg.norm(yh))
check("14г тяжёлые хвосты: эмпирическое ст. откл. нуля знаков = формуле (±10 %), а не 1/√N", abs(ch.std() / sh - 1) < .1 and sh > 3 / np.sqrt(5000),
      f"эмп. {ch.std():.4f}, формула {sh:.4f}, 1/√N {1 / np.sqrt(5000):.4f}; доля ≥ 3·ст. откл. {np.mean(ch >= 3 * sh):.4f} ≤ e^−4,5 {np.exp(-4.5):.4f}")
check("14г′ Хёфдинг на тех же выборках: доля cos ≥ 3·s не больше exp(−4,5)", np.mean(ch >= 3 * sh) <= np.exp(-4.5))
Dg = W.sub(gauge_shift(pa, np.random.default_rng(143), 44), pa); o2g = W.m2_null(Dg, 44, 12, np.random.default_rng(144))
check("14д М2 положительный контроль: чистый калибровочный сдвиг → ни одна из 199 выборок не выше", o2g["mc_B"] == 199 and o2g["mc_ge_S"] == 0
      and abs(W.gauge_share(Dg, 44)["share_S"] - 1) < 1e-9, f"{o2g['mc_ge_S']} {o2g['mc_max_S']:.3f}")
Dn = {k: r14.normal(size=np.shape(pa[k])) for k in W.KEYS}
def old_m2(D, rng, reps=5):  # прежний код (ревизия 522b17b2) — первые 5 выборок и среднее не изменились
    fl = [W.gauge_share({x: D[x] * np.where(rng.random(D[x].shape) < .5, -1., 1.) for x in W.KEYS}, 44) for _ in range(reps)]
    return float(np.mean([f["share_S"] for f in fl]))
check("14е М2: signs_S — как в прежнем коде (тот же поток, первые 5 выборок)", W.m2_null(Dn, 44, 12, np.random.default_rng(145))["signs_S"] == old_m2(Dn, np.random.default_rng(145)))
pv = []
for j in range(60):
    rj = np.random.default_rng(1500 + j); Dj = {k: rj.normal(size=np.shape(pa[k])) for k in W.KEYS}; oj = W.m2_null(Dj, 44, 12, np.random.default_rng(1600 + j))
    pv.append((1 + oj["mc_ge_S"]) / 200)
check("14ж М2 отрицательный контроль: 60 изотропных сдвигов → p около равномерного (среднее 0,5 ± 0,12; p ≤ 0,005 не чаще 2 раз)",
      abs(np.mean(pv) - .5) < .12 and sum(p <= .005 for p in pv) <= 2, f"среднее {np.mean(pv):.3f}, p ≤ 0,005: {sum(p <= .005 for p in pv)}")
Dz = {k: r14.normal(size=np.shape(pa[k])) for k in W.KEYS}  # сдвиг, ортогональный калибровочным направлениям: доля 0
for g_ in W.GATES:
    for lo, hi in wsym.blocks(44): Dz["W" + g_][lo:hi] -= Dz["W" + g_][lo:hi].mean(0)
    Dz["b" + g_][:] = 0.
Dz["Wo"] -= Dz["Wo"].mean(1, keepdims=True); Dz["bo"] -= Dz["bo"].mean()
o2z = W.m2_null(Dz, 44, 12, np.random.default_rng(146), mc=37)
check("14к М2: доля 0 → все mc выборок не меньше; mc передаётся (37)", abs(W.gauge_share(Dz, 44)["share_S"]) < 1e-20 and o2z["mc_B"] == 37 and o2z["mc_ge_S"] == 37,
      f"{W.gauge_share(Dz, 44)['share_S']:.2e} {o2z['mc_ge_S']}")
rr = np.random.default_rng(147); dr = [W.gauge_share({x: Dn[x] * np.where(rr.random(Dn[x].shape) < .5, -1., 1.) for x in W.KEYS}, 44)["share_S"] for _ in range(199)]
o2r = W.m2_null(Dn, 44, 12, np.random.default_rng(147)); ob = W.gauge_share(Dn, 44)["share_S"]
check("14л М2: 199 выборок тем же потоком — max, ст. откл. и счёт не меньших совпадают (второй способ)",
      o2r["mc_max_S"] == max(dr) and abs(o2r["mc_sd_S"] - np.std(dr)) < 1e-15 and o2r["mc_ge_S"] == sum(x >= ob for x in dr), f"{o2r['mc_ge_S']}")
F14 = {k: np.where(r14.random(np.shape(pa[k])) < .5, 0., r14.exponential(size=np.shape(pa[k]))) for k in W.KEYS}  # половина — равные нули
D14 = {k: r14.normal(size=np.shape(pa[k])) for k in W.KEYS}; o6z = W.m6(F14, D14); n14 = sum(np.size(pa[k]) for k in W.KEYS)
check("14з М6: n — число координат, z_perm = ρ·√(n − 1)", o6z["n"] == n14 and abs(o6z["z_perm"] - o6z["spearman_F_absD"] * np.sqrt(n14 - 1)) < 1e-9)
f14, d14 = cat14(F14), np.sqrt(cat14({k: D14[k] ** 2 for k in W.KEYS}))
rp = np.array([W.spearman(f14, d14[r14.permutation(n14)]) for _ in range(400)])
check("14и М6: перестановочная дисперсия ρ = 1/(n − 1) и при равных значениях (±15 %)", abs(rp.var() * (n14 - 1) - 1) < .15 and abs(rp.mean()) < 3 / np.sqrt(n14 * 400),
      f"var·(n−1) {rp.var() * (n14 - 1):.3f}")

import shutil  # временные папки теста — убрать (р1 № 14б)
for d in [tmp, *dirs]: shutil.rmtree(d, ignore_errors=True)
print("ИТОГ: всё прошло" if not FAILS else f"ИТОГ: сбои — {', '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
