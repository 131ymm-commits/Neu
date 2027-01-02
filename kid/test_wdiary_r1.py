"""Копия автора (16.12.2026, после вердиктов WEIGHTS-01 р1): файл проверяющего из patch_test_wdiary_r1.diff без изменений.
Дополнение Независимого проверяющего к самопроверке kid/wdiary.py (WEIGHTS-01, раунд 1, этап «замысел»).
Проверки P1–P19 убивают живых мутантов раунда, которые меняют поведение (reviewer/rounds/2026-12-16_WEIGHTS-01_1/mutants:
45 из 49 живых на kid/test_wdiary.py и kid/test_wsym.py из 122; S14 ловит только test_wsym.py, P6б — и этот тест). Каждая — второй способ (своя формула над файлами снимков) или
построенный вход, где кандидаты расходятся по решению. Обучения нет; заглушки — случайные веса GRU kid/gru.py.
Запуск: OMP_NUM_THREADS=1 python3 kid/test_wdiary_r1.py — последняя строка «ИТОГ: всё прошло»."""
import json, os, shutil, subprocess, sys, tempfile
os.environ.update(KID_CELL="gru", KID_ORDER="msb", KID_LEN="7")
for v in ("NOAH_SUBJ", "NOAH_GROWS", "NOAH_FINAL", "KID_TASKS", "KID_EMA", "KID_DREAMFRESH", "KID_GROW"): os.environ.pop(v, None)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import kid2 as K, gru, wsym
import wdiary as W

FAILS = []
def check(name, ok, info=""):
    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAILS.append(name))

KEYS = W.KEYS
f64 = lambda d: {k: np.asarray(v, np.float64) for k, v in d.items()}
nrm = lambda d: float(np.sqrt(sum((np.asarray(d[k], np.float64) ** 2).sum() for k in KEYS)))
def cka2(A, B):  # линейная CKA через матрицы Грама
    A = A - A.mean(0); B = B - B.mean(0); K1, L1 = A @ A.T, B @ B.T
    return float((K1 * L1).sum() / np.sqrt((K1 * K1).sum() * (L1 * L1).sum()))
def rnd_net(rng, IN, H, out_scale=1.):
    g = lambda a, b: rng.normal(0, a ** -.5, (a, b))
    return {"Wz": g(IN, H), "Uz": g(H, H), "bz": rng.normal(0, .3, H), "Wr": g(IN, H), "Ur": g(H, H), "br": rng.normal(0, .3, H),
            "Wn": g(IN, H), "Un": 2 * g(H, H), "bn": rng.normal(0, .3, H), "Wo": out_scale * 3 * g(H, 10), "bo": rng.normal(0, .5, 10)}
def grow(p, rng, IN, H):  # рост как в школе: строки входа нулями, новые нейроны — случайные входы, нулевые выходы
    H0, IN0 = p["Uz"].shape[0], p["Wz"].shape[0]; k = H - H0; q = {}
    for kk in ("Wz", "Wr", "Wn"): q[kk] = np.concatenate([np.concatenate([p[kk], np.zeros((IN - IN0, H0))]), rng.normal(0, IN ** -.5, (IN, k))], 1)
    for kk in ("Uz", "Ur", "Un"): q[kk] = np.concatenate([np.concatenate([p[kk], np.zeros((k, H0))]), rng.normal(0, H ** -.5, (H, k))], 1)
    for kk in ("bz", "br", "bn"): q[kk] = np.concatenate([p[kk], np.zeros(k)])
    q["Wo"] = np.concatenate([p["Wo"], np.zeros((k, 10))]); q["bo"] = p["bo"].copy(); return q
class Net:  # то, что читает kid2.save
    K = KEYS
    def __init__(s, p, m, v, t, F=None, A=None, ema=None):
        s.p, s.m, s.v, s.t, s.fisher, s.anchor = p, m, v, t, F, A
        if ema is not None: s.ema = ema
f32 = lambda d: {k: np.asarray(v, np.float32) for k, v in d.items()}
def snapshot(path, pk, pt, rng, meta, t):
    st = lambda p: ({k: rng.normal(0, 1e-3, np.shape(v)) for k, v in p.items()}, {k: rng.uniform(1e-8, 1e-5, np.shape(v)) for k, v in p.items()})
    (mk, vk), (mt, vt) = st(pk), st(pt); F = {k: rng.exponential(1e-4, np.shape(v)) for k, v in pk.items()}
    os.makedirs(path, exist_ok=True)
    K.save(path, {"kid": Net(f32(pk), f32(mk), f32(vk), t, f32(F), f32(pk), f32(pk)), "twin": Net(f32(pt), f32(mt), f32(vt), t)}, dict(meta), None)

TMP = tempfile.mkdtemp(prefix="wdiary_r1_")
try:
    # ---------- цепочка из трёх снимков: рост 40/12 → 44/16, затем ровный день; малыш и близнец различны ----------
    rng = np.random.default_rng(161220)
    k0 = rnd_net(rng, 40, 12); t0 = {k: v + rng.normal(0, .3 * np.std(v) + 1e-3, np.shape(v)) for k, v in k0.items()}
    k1 = {k: v + rng.normal(0, .2 * np.std(v) + 1e-3, np.shape(v)) for k, v in grow(k0, rng, 44, 16).items()}
    t1 = {k: v + rng.normal(0, .2 * np.std(v) + 1e-3, np.shape(v)) for k, v in grow(t0, rng, 44, 16).items()}
    k2 = {k: v + rng.normal(0, .2 * np.std(v) + 1e-3, np.shape(v)) for k, v in k1.items()}; t2 = {k: v + rng.normal(0, .2 * np.std(v) + 1e-3, np.shape(v)) for k, v in t1.items()}
    dirs = [os.path.join(TMP, f"s{i}") for i in range(3)]
    for d, (pk, pt), (day, stage, t) in zip(dirs, ((k0, t0), (k1, t1), (k2, t2)), ((10, 5, 1000), (20, 7, 2000), (30, 7, 3000))):
        snapshot(d, pk, pt, rng, {"day": day, "stage": stage, "subj": 0}, t)
    Z = [np.load(os.path.join(d, "state.npz")) for d in dirs]; MT = [json.load(open(os.path.join(d, "meta.json"))) for d in dirs]
    P = lambda z, who: {k: np.asarray(z[f"{who}.{k}"], np.float64) for k in KEYS}
    def cm(p, IN, H):  # общий блок — своя запись
        return {k: (p[k][:IN, :H] if k in ("Wz", "Wr", "Wn") else p[k][:H, :H] if k[0] == "U" else p[k][:H] if k in ("bz", "br", "bn", "Wo") else p[k]) for k in KEYS}
    calls = []; orig_m3f = W.m3f
    W.m3f = lambda pa_c, pb, S, order, rng_: (calls.append({k: np.array(v) for k, v in pa_c.items()}), orig_m3f(pa_c, pb, S, order, rng_))[1]
    try: out = W.run(dirs, K, n_probes=150, seed=7)
    finally: W.m3f = orig_m3f
    A, B = P(Z[0], "kid"), P(Z[1], "kid"); cA, cB = cm(A, 40, 12), cm(B, 40, 12)
    # P1 (K03): М4 по снимкам — знак −a у A против знака B − A (своя запись шага kid2.RNN.step)
    t_ = MT[0]["kid_t"]; a = {k: (np.asarray(Z[0][f"kid.m.{k}"], np.float64) / (1 - .9 ** t_)) / (np.sqrt(np.asarray(Z[0][f"kid.v.{k}"], np.float64) / (1 - .999 ** t_)) + 1e-8) for k in KEYS}
    x = np.concatenate([-cm(a, 40, 12)[k].ravel() for k in KEYS]); y = np.concatenate([(cB[k] - cA[k]).ravel() for k in KEYS]); ok = (x != 0) & (y != 0)
    agree = float((np.sign(x[ok]) == np.sign(y[ok])).mean())
    check("P1 М4 в run(): совпадение знака −a(A) и B − A (своя запись)", abs(out["pairs"][0]["kid"]["m4"]["pred"]["agree"] - agree) < 1e-12 and abs(agree - .5) > 1e-3,
          f"{out['pairs'][0]['kid']['m4']['pred']['agree']:.4f} против {agree:.4f}")
    # P2 (K96): М8 пары — CKA активностей A и B на пробах пары (зерно seed + 1000 + 0)
    pr0 = W.make_probes(K, list(range(min(MT[0]["stage"], 19) + 1)), 150, 7 + 1000)
    hA = np.concatenate([np.concatenate(W.fwd({k: Z[0][f"kid.{k}"] for k in KEYS}, np.ascontiguousarray(X[:, :, :40]), "msb", keep=True)[1]) for X in pr0]).astype(np.float64)
    hB = np.concatenate([np.concatenate(W.fwd({k: Z[1][f"kid.{k}"] for k in KEYS}, np.ascontiguousarray(X[:, :, :44]), "msb", keep=True)[1]) for X in pr0]).astype(np.float64)
    check("P2 М8 в run(): CKA A и B на пробах пары (второй способ)", abs(out["pairs"][0]["kid"]["m8"]["next"]["cka_all"] - cka2(hA, hB)) < 1e-9 and cka2(hA, hB) < .999,
          f"{out['pairs'][0]['kid']['m8']['next']['cka_all']:.6f} против {cka2(hA, hB):.6f}")
    # P3 (K95, K94): нормы и М10 сырой — у каждого своё, по файлам снимков
    check("P3а М7: нормы близнеца — его собственные", all(abs(out["norms"][i]["twin"]["all"]["Un"] - np.linalg.norm(P(Z[i], "twin")["Un"])) < 1e-9 for i in range(3))
          and abs(out["norms"][0]["twin"]["all"]["Un"] - out["norms"][0]["kid"]["all"]["Un"]) > 1e-6)
    check("P3б М10 в run(): сырое ‖близнец − малыш‖/‖малыш‖ по файлам", all(abs(out["same_day"][i]["m10"]["raw"] - nrm({k: P(Z[i], "twin")[k] - P(Z[i], "kid")[k] for k in KEYS}) / nrm(P(Z[i], "kid"))) < 1e-9 for i in range(3)))
    # P3в (X01, X02, X03): М10 в run() — перестановка и знаки из М9 того же дня; блоки роста — только до H; запись цепочки
    i3 = 1; s3 = {w: {k: Z[i3][f"{w}.{k}"] for k in KEYS} for w in ("kid", "twin")}
    pr3 = W.make_probes(K, list(range(min(MT[i3]["stage"], 23) + 1)), 150, 7 + 5000 + i3)
    hK3, aK3 = W.acts(s3["kid"], pr3, "msb"); hT3, aT3 = W.acts(s3["twin"], pr3, "msb")
    _, pm3, sg3 = W.m9(hK3, hT3, hT3, aK3, aT3, [(0, 16)], np.random.default_rng(0))
    check("P3в М10 в run(): выравнивание перестановкой и знаками М9 того же дня", abs(out["same_day"][i3]["m10"]["aligned_fixed"] - W.m10(s3["kid"], s3["twin"], pm3, sg3, 44)["aligned_fixed"]) < 1e-12
          and (sg3 < 0).any())
    check("P3г блоки роста — только внутри H (у пары 12 → 16 один блок 0–11); has_F малыша — да", list(out["pairs"][0]["kid"]["m1"]["neuron_rel"]) == ["0-11"]
          and list(out["norms"][0]["kid"]["Un_by_block"]) == ["0-11"] and list(out["norms"][1]["kid"]["Un_by_block"]) == ["0-11", "12-15"] and all(c["has_F"] is True for c in out["chain"]))
    # P4 (K93): М3ф получает общий блок A, а не B
    check("P4 М3ф в run(): первый аргумент — общий блок A (малыш и близнец пары 0)", len(calls) == 4 and all(np.array_equal(calls[0][k], cA[k]) for k in KEYS)
          and all(np.array_equal(calls[1][k], cm(P(Z[0], "twin"), 40, 12)[k]) for k in KEYS))

    # ---------- функции по отдельности ----------
    xq = np.arange(1., 22.)
    q = W.quant(xq)  # P5 (K10, K11)
    check("P5 квантили: q10 и q90 — np.quantile 0,1 и 0,9", abs(q["q10"] - np.quantile(xq, .1)) < 1e-12 and abs(q["q90"] - np.quantile(xq, .9)) < 1e-12 and abs(q["q50"] - 11) < 1e-12)
    # P6 (K13, K14, S22, S14): М1 после калибровки — своя запись; канон — нулевые средние блоков
    pa = f64(k1); pb = {k: v + np.random.default_rng(3).normal(0, .1, np.shape(v)) for k, v in pa.items()}
    def canon(p, IN):  # своя запись канона: среднее строк блока → смещение, W_o по строкам и b_o — к нулю
        q_ = {k: np.array(v, np.float64) for k, v in p.items()}
        for g in "zrn":
            for lo, hi in ((0, 10), (10, 20), (20, IN)): c = q_["W" + g][lo:hi].mean(0); q_["W" + g][lo:hi] -= c; q_["b" + g] += c
        q_["Wo"] -= q_["Wo"].mean(1, keepdims=True); q_["bo"] -= q_["bo"].mean(); return q_
    ka, kb = canon(pa, 44), canon(pb, 44); o1 = W.m1(pa, pb, 44, [(0, 16)])
    check("P6а М1 fixed и all_fixed — своя запись канона", abs(o1["all_fixed"] - nrm({k: kb[k] - ka[k] for k in KEYS}) / nrm(ka)) < 1e-12
          and all(abs(o1["fixed"][k] - np.linalg.norm(kb[k] - ka[k]) / np.linalg.norm(ka[k])) < 1e-12 for k in KEYS) and o1["all_fixed"] > .01)
    gf = wsym.gauge_fix(pa, 44)
    check("P6б gauge_fix — канон с нулевыми средними блоков (0–9, 10–19, 20–IN−1), W_o по строкам и b_o; блоки входа", wsym.blocks(44) == ((0, 10), (10, 20), (20, 44))
          and all(np.abs(gf["W" + g][lo:hi].mean(0)).max() < 1e-12 for g in "zrn" for lo, hi in wsym.blocks(44))
          and np.abs(gf["Wo"].mean(1)).max() < 1e-12 and abs(gf["bo"].mean()) < 1e-12 and all(np.allclose(gf[k], ka[k], atol=1e-12) for k in KEYS))
    # P7 (K27, K30): косинус и М5 после калибровки
    check("P7а cos: (1, 0) и (3, 4) → 0,6", abs(W.cos(np.array([1., 0.]), np.array([3., 4.])) - .6) < 1e-15)
    r7 = np.random.default_rng(4)
    def gshift(p, r):
        q_ = {k: np.array(v, np.float64) for k, v in p.items()}
        for g in "zrn":
            for lo, hi in wsym.blocks(44): c = r.normal(size=16); q_["W" + g][lo:hi] += c; q_["b" + g] -= c
        return q_
    pb7 = {k: v + .2 * r7.normal(size=np.shape(v)) for k, v in gshift(pa, r7).items()}; pc7 = {k: v + .2 * r7.normal(size=np.shape(v)) for k, v in gshift(pb7, r7).items()}
    o7 = W.m5(pa, pb7, pc7, 44); ka7, kb7, kc7 = canon(pa, 44), canon(pb7, 44), canon(pc7, 44)
    cat = lambda d: np.concatenate([np.asarray(d[k]).ravel() for k in KEYS])
    f1, f2 = cat({k: kb7[k] - ka7[k] for k in KEYS}), cat({k: kc7[k] - kb7[k] for k in KEYS})
    check("P7б М5 all_fixed — косинус канонических сдвигов (своя запись)", abs(o7["all_fixed"] - f1 @ f2 / np.linalg.norm(f1) / np.linalg.norm(f2)) < 1e-12)
    # P8 (K51, K52): активности всех шагов, ответы — argmax
    pk8 = {k: Z[1][f"kid.{k}"] for k in KEYS}; pr8 = W.make_probes(K, list(range(8)), 200, 3); h8, a8 = W.acts(pk8, pr8, "msb")
    ans = np.concatenate([W.fwd(pk8, np.ascontiguousarray(X[:, :, :44]), "msb")[0].argmax(1) for X in pr8])
    check("P8 acts: строк Σ T·n (все шаги), ответы — argmax вероятностей", h8.shape == (sum(X.shape[0] * X.shape[1] for X in pr8), 16) and np.array_equal(a8, ans) and len(set(ans.tolist())) > 1)
    # P9 (K55): точность — доля верных
    S9 = {"cur": [K.batch(np.random.default_rng(5), [f] * 60, nd=4) for f in (0, 3)]}
    want = sum(int((W.fwd(pk8, np.ascontiguousarray(X[:, :, :44]), "msb")[0].argmax(1) == Y).sum()) for X, Y in S9["cur"]) / 120
    check("P9 accs: доля верных ответов (своя запись)", abs(W.accs(pk8, S9, "msb")["cur"] - want) < 1e-15 and want != .5, f"{want:.4f}")
    # P10 (K57): усечение до ранга R — ранг R и остаток Эккарта — Янга
    D10 = np.random.default_rng(6).normal(size=(10, 10)); s10 = np.linalg.svd(D10, compute_uv=False); T2 = W.trunc(D10, 2)
    check("P10 trunc(D, 2): ранг 2, ‖D − T‖² = Σ_{i>2} σ²", np.linalg.matrix_rank(T2) == 2 and abs(((D10 - T2) ** 2).sum() - (s10[2:] ** 2).sum()) < 1e-9)
    # P11 (K59, K63, K111): правило «держит» — обе группы, допуск ровно 0,01 (пары счётов k/2000)
    def m3f_seq(rows):
        seq = iter([{"cur": .5, "old": .5}] + rows + [{"cur": .5, "old": .5}] * (8 - len(rows)) + [{"cur": .1, "old": .1}]); o = W.accs; W.accs = lambda p, S, order: next(seq)
        try: return W.m3f({g: np.zeros((4, 4)) for g in ("Uz", "Ur", "Un")}, {g: np.ones((4, 4), np.float32) for g in ("Uz", "Ur", "Un")}, {}, "msb", np.random.default_rng(0))["func_rank"]
        finally: W.accs = o
    r_a = m3f_seq([{"cur": 1010 / 2000, "old": 970 / 2000}])  # R=0: текущий держит, прежние — нет → ранг 1
    r_b = m3f_seq([{"cur": 1021 / 2000, "old": .5}, {"cur": 1020 / 2000, "old": .5}])  # R=0: 0,0105 — нет; R=1: ровно 0,01 — держит
    check("P11 М3ф: держат обе группы; 0,0105 — не держит, ровно 0,01 — держит", r_a == 1 and r_b == 1, f"{r_a}, {r_b}")
    # P12 (K65, K66, K68): порог постоянного нейрона с обеих сторон; ρ нейрона с собой — ровно 1
    r12 = np.random.default_rng(8); c0 = r12.normal(size=300); z0 = (c0 - c0.mean()) / c0.std()
    A12 = np.stack([c0, .1 + 5e-6 * z0, .1 + 5e-7 * z0, r12.normal(size=300)], 1); C12 = W.corr(A12, A12)
    check("P12а ст. откл. 5e-6 — живой (ρ ≈ 1 с источником), 5e-7 — постоянный (0)", C12[0, 1] > .999 and (C12[2] == 0).all() and (C12[:, 2] == 0).all())
    check("P12б ρ нейрона с собой = 1 (знаменатель и числитель с одним ddof)", all(abs(C12[i, i] - 1) < 1e-12 for i in (0, 1, 3)))
    # P13 (K71, K74, K108): М8 — знак ρ с собой, |ρ| пары по сопоставлению, порог 0,9
    r13 = np.random.default_rng(9); hA13 = r13.normal(size=(400, 4)); hB13 = hA13.copy(); hB13[:, 0] = -hA13[:, 0]
    o13 = W.m8(hA13, hB13, r13.normal(size=(400, 4)))
    check("P13а М8: ρ нейрона с собой со знаком (−1 у перевёрнутого)", abs(o13["next"]["self_rho"]["mean"] - .5) < 1e-12)
    o13b = W.m8(hA13, hA13[:, [1, 0, 3, 2]], r13.normal(size=(400, 4)))
    check("P13б М8: |ρ| пары — по сопоставлению (переставленная копия → 1), тождественных 0", o13b["next"]["matched_abs_rho"]["q10"] > 1 - 1e-9 and o13b["next"]["ident"] == 0)
    za = (hA13[:, 1] - hA13[:, 1].mean()) / hA13[:, 1].std(); zr = r13.normal(size=400); zr -= zr.mean(); zr -= (zr @ za) / (za @ za) * za; zr /= zr.std()
    hB13c = hA13.copy(); hB13c[:, 1] = .895 * za + np.sqrt(1 - .895 ** 2) * zr
    check("P13в М8: доля ρ ≥ 0,9 — нейрон с ρ = 0,895 не входит", W.m8(hA13, hB13c, hB13c)["next"]["frac_rho_ge_0.9"] == .75)
    # P14 (K72, K75): живые пары — по сопоставлению; постоянные B — и среди новых нейронов
    r14 = np.random.default_rng(10); hA14 = r14.normal(size=(300, 3)); n_ = lambda: .1 * r14.normal(size=300)
    hB14 = np.stack([hA14[:, 0] + n_(), np.full(300, .3), hA14[:, 1] + n_(), hA14[:, 2] + n_()], 1); o14 = W.m8(hA14, hB14, hB14)
    hB14b = np.concatenate([hA14 + .1 * r14.normal(size=(300, 3)), np.full((300, 1), .7)], 1)
    check("P14 М8: живые пары по сопоставлению (3, тождественных 1/3); постоянный новый нейрон B считается", o14["next"]["n_live"] == 3 and abs(o14["next"]["ident_live"] - 1 / 3) < 1e-12
          and W.m8(hA14, hB14b, hB14b)["const_B"] == 1)
    # P15 (K76, K77, K78, K80, K81, K82): М9 по блокам, ответы, контроль необученной, знак постоянного, CKA
    r15 = np.random.default_rng(11); hK = r15.normal(size=(500, 8)); hK[:, 2] = .4; hT = hK[:, [0, 1, 2, 3, 5, 4, 7, 6]] + .05 * r15.normal(size=(500, 8)); hT[:, 2] = .4
    hU = r15.normal(size=(500, 8)); aK = r15.integers(0, 10, 500); aT = aK.copy(); aT[:100] = (aT[:100] + 1) % 10
    res, m15, sg = W.m9(hK, hT, hU, aK, aT, [(0, 4), (4, 8)], np.random.default_rng(12))
    C15 = W.corr(hK, hT); CU = W.corr(hK, hU); mu = W.hungarian(CU)
    check("P15а М9: тождество и |ρ| пары по блокам (блок 4–7 переставлен)", res["ident_by_block"] == {"0-3": 1.0, "4-7": 0.0}
          and res["matched_abs_rho_by_block"]["4-7"]["q10"] > .99 and res["ident_abs_rho_by_block"]["4-7"]["q90"] < .5)
    check("P15б М9: совпадение ответов — доля (0,8), CKA малыш–близнец и контроль необученной — своя запись", abs(res["answers_agree"] - .8) < 1e-12
          and abs(res["cka"] - cka2(hK, hT)) < 1e-9 and abs(res["untrained"]["matched_abs_rho"]["mean"] - np.abs(CU[np.arange(8), mu]).mean()) < 1e-12
          and abs(res["untrained"]["matched_abs_rho"]["mean"] - np.abs(W.corr(hT, hU)[np.arange(8), W.hungarian(W.corr(hT, hU))]).mean()) > 1e-6)
    check("P15в М9: знак пары с постоянным нейроном — +1", sg[2] == 1)
    # P16 (K84, K85): М10 — знаменатель и «без перестановки» в каноне (своя запись)
    pk16 = f64(k1); r16 = np.random.default_rng(13); perm16 = r16.permutation(16); sign16 = r16.choice([-1., 1.], 16)
    pt16 = {k: v + .05 * r16.normal(size=np.shape(v)) for k, v in gshift(wsym.transform(pk16, perm16, sign16), r16).items()}
    inv16, _ = wsym.inverse(perm16, sign16); o16 = W.m10(pk16, pt16, inv16, sign16[inv16], 44)
    kk16 = canon(pk16, 44); kal = canon(wsym.transform(pt16, inv16, sign16[inv16]), 44); kt16 = canon(pt16, 44)
    check("P16 М10: aligned_fixed и fixed_noperm — канонические расстояния / ‖κ(малыш)‖", abs(o16["aligned_fixed"] - nrm({k: kal[k] - kk16[k] for k in KEYS}) / nrm(kk16)) < 1e-12
          and abs(o16["fixed_noperm"] - nrm({k: kt16[k] - kk16[k] for k in KEYS}) / nrm(kk16)) < 1e-12 and o16["aligned_fixed"] > 1e-3)
    # P17 (K86, K114): необученная сеть — инициализация kid/gru.py со своим зерном, первые IN строк входа
    K._setH(12); g17 = gru.GRU(np.random.default_rng(20)); u17 = W.untrained(K, 40, 12, 20)
    check("P17 необученная: GRU(default_rng(seed)), входы — первые IN строк; другое зерно — другая сеть",
          all(np.array_equal(u17[k], (g17.p[k][:40] if k in ("Wz", "Wr", "Wn") else g17.p[k])) for k in KEYS) and not np.array_equal(W.untrained(K, 40, 12, 21)["Uz"], u17["Uz"]))
    # P19 (X04, X05, X06): голова σ, |ρ| тождественной пары по модулю, CKA контроля в М8 — своя запись
    D19 = np.random.default_rng(15).normal(size=(9, 9)); s19 = np.linalg.svd(D19, compute_uv=False)
    r19 = np.random.default_rng(16); h19 = r19.normal(size=(300, 4)); g19 = h19.copy(); g19[:, 1] = -h19[:, 1]; u19 = r19.normal(size=(300, 4))
    o19 = W.m9(h19, g19, u19, np.zeros(300, int), np.zeros(300, int), [(0, 4)], np.random.default_rng(1))[0]; o19b = W.m8(h19, g19, u19)
    check("P19 sv_head — 5 верхних σ; |ρ| тождественной пары ≥ 0 (перевёрнутый нейрон → 1); CKA необученной в М8 — с ней самой",
          np.allclose(W.lowrank(D19)["sv_head"], s19[:5], rtol=0, atol=1e-12) and abs(o19["ident_abs_rho_by_block"]["0-3"]["q10"] - 1) < 1e-9
          and abs(o19b["untrained"]["cka_all"] - cka2(h19, u19)) < 1e-9 and abs(cka2(h19, u19) - cka2(h19, g19)) > .1)
    # P18 (K104, K105): main() как в задании пилота — школа (NOAH_SUBJ=1, коды до 34), М3ф включён по умолчанию
    r18 = np.random.default_rng(14); s0 = rnd_net(r18, 55, 12); s1 = grow({k: v + .1 * r18.normal(size=np.shape(v)) for k, v in s0.items()}, r18, 55, 14)
    sd = [os.path.join(TMP, "school0"), os.path.join(TMP, "school1")]
    for d, p_, day in zip(sd, (s0, s1), (6289, 6782)): snapshot(d, p_, {k: v + .1 * r18.normal(size=np.shape(v)) for k, v in p_.items()}, r18, {"day": day, "stage": 34, "subj": 1}, 1250 * day)
    env = dict(os.environ, KID_CELL="gru", KID_ORDER="msb", KID_LEN="7", KID_TASKS="matmul", NOAH_SUBJ="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    js = os.path.join(TMP, "main.json"); p18 = subprocess.run([sys.executable, os.path.join(HERE, "wdiary.py"), "--json", js, "--probes", "100", "--seed", "5", *sd], capture_output=True, text=True, env=env, timeout=300)
    o18 = json.load(open(js)) if p18.returncode == 0 else None
    check("P18 main(): школа с NOAH_SUBJ=1 читается (коды до 34), М3ф по умолчанию включён", o18 is not None and [c["IN"] for c in o18["chain"]] == [55, 55]
          and "m3f" in o18["pairs"][0]["kid"] and o18["pairs"][0]["kid"]["m3f"]["base"]["cur"] is not None, (p18.stderr.strip().splitlines() or [""])[-1][:200])
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("ИТОГ: всё прошло" if not FAILS else f"ИТОГ: сбои — {', '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
