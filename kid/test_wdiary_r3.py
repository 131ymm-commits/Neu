"""Самопроверка правок kid/wdiary.py по раунду 2 проверяющего WEIGHTS-01 (этап «пилот»: № 1–6, 10; до PREREG) на заглушках.
Правда — по построению или вторым способом. Моя (автора), 16–17.12.2026. Обучение — не дольше 200 шагов, только как проверка кода.
Запуск: python3 kid/test_wdiary_r3.py — последняя строка «ИТОГ: всё прошло»."""
import json, os, sys, tempfile
os.environ.update(KID_CELL="gru", KID_ORDER="msb", KID_LEN="7")
for v in ("NOAH_SUBJ", "NOAH_GROWS", "NOAH_FINAL", "KID_TASKS", "KID_EMA", "KID_DREAMFRESH", "KID_GROW", "KID_DAY"): os.environ.pop(v, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kid2 as K
import gru
import wdiary as W

FAILS = []
def check(name, ok, info=""):
    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAILS.append(name))
def rand_p(IN, H, rng, C=10):
    s = lambda *sh: rng.normal(size=sh)
    return {"Wz": s(IN, H), "Uz": s(H, H), "bz": s(H), "Wr": s(IN, H), "Ur": s(H, H), "br": s(H), "Wn": s(IN, H), "Un": s(H, H), "bn": s(H),
            "Wo": s(H, C), "bo": s(C)}
def orth_to(x, *others):
    for o in others: x = x - (x * o).sum() / (o * o).sum() * o
    return x
cat_ = lambda d: np.concatenate([np.asarray(d[k], np.float64).ravel() for k in W.KEYS])
r = np.random.default_rng(303)

# Т0. Постоянные — литералами (таблица постоянных README §7 и PREREG), мимо кода
check("Т0 сетка М3ф, допуск 0,02, 400 примеров, 3 повтора нуля остатка, B бутстрепа 100, σ лестницы",
      W.RANKS_T == (0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 192, 224) and W.TOL_T == .02 and W.N_T == 400 and W.RESID_REPS == 3 and W.BOOT_B == 100
      and tuple(W.LADDER_SIG) == (0., .02, .05, .1, .2, .5, 1.))

# Т1. lr суток малыша — среднеквадратичный по расписанию kid2 (р2 № 4); второй способ — цикл по шагам дня и ночи
def rms(f):
    day = [1e-3 * (1 - .5 * i / K.DAY) * f for i in range(0, K.DAY, K.B)]; night = [5e-4] * len(range(0, K.NIGHT, K.B))
    x = np.array(day + night); return float(np.sqrt((x ** 2).mean())), float(x.mean())
(lo, mlo), (hi, mhi) = rms(1.), rms(1.2)
check("Т1 lr малыша = √(среднее lr²) суток при настроении ≤ 0 и > 0 (до 4 знаков), близнец 1e-3; среднеквадратичный выше среднего",
      abs(W.LR_EFF["kid"][0] - lo) < 5e-8 and abs(W.LR_EFF["kid"][1] - hi) < 5e-8 and W.LR_EFF["twin"] == (1e-3, 1e-3) and lo > mlo and hi > mhi
      and (K.DAY, K.NIGHT, K.B) == (20000, 20000, 32), f"{lo:.4e} {hi:.4e} (среднее {mlo:.4e} {mhi:.4e})")

# Т2. Сетка М3ф и узлы нуля остатка при H 90, 180, 210, 240 (р2 № 3); accs и with_U — заглушки
want = {90: [0, 1, 2, 4, 8, 16, 32, 64, 90], 180: [0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 180],
        210: [0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 192, 210], 240: [0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 192, 224, 240]}
oa, ow = W.accs, W.with_U; W.accs = lambda p, S, order: {"t": .5}; W.with_U = lambda pb, pa_c, newU: None; got = {}
try:
    for H in want:
        pa_ = {"U" + g: np.zeros((H, H)) for g in W.GATES}; pb_ = {"U" + g: r.normal(size=(H, H)).astype(np.float32) for g in W.GATES}
        o = W.m3f_task(pa_, pb_, {}, {}, "msb", np.random.default_rng(1)); got[H] = (o["grid"], [x["R"] for x in o["resid_null"]])
finally: W.accs, W.with_U = oa, ow
check("Т2 сетка — степени двойки до 128, затем 160, 192, 224 ниже H и полный H; нуль остатка — на двух верхних узлах ниже H",
      all(got[H][0] == want[H] and got[H][1] == want[H][-3:-1] for H in want), str({H: got[H][1] for H in got}))

# Т3. База М4 sign(p) без радиальной составляющей (р2 № 2): общий коэффициент c = ⟨Δ, W_A⟩/‖W_A‖², знаки Δ − c·W_A против знаков W_A
pa3 = rand_p(44, 12, r); m3 = {k: orth_to(r.normal(size=v.shape), v) for k, v in pa3.items()}; D3 = {k: 2 * pa3[k] + .3 * m3[k] for k in pa3}
o3 = W.m4_bases(pa3, None, D3); x3, y3 = cat_(pa3), .3 * cat_(m3); ok3 = (x3 != 0) & (y3 != 0); same3 = np.sign(x3[ok3]) == np.sign(y3[ok3])
check("Т3 рост 2·W_A + шум ⟂ W_A: c = 2; sign(p) почти всегда «да», без радиальной — доля знаков шума (второй способ, около ½)",
      abs(o3["radial_coef"] - 2) < 1e-12 and o3["sign_p"]["agree"] > .9 and abs(o3["sign_p_perp"]["agree"] - same3.mean()) < 1e-12
      and abs(o3["sign_p_perp"]["agree_w"] - (same3 * np.abs(y3[ok3])).sum() / np.abs(y3[ok3]).sum()) < 1e-12 and abs(same3.mean() - .5) < .05,
      f"{o3['sign_p']['agree']:.3f} {o3['sign_p_perp']['agree']:.3f}")

# Т4. γ⊥ (р2 № 10): ‖(W_t − W_s) ⟂ W_s‖ на log Δt
IN4, H4 = 44, 8; t4 = [0, 3, 7, 20, 41]; base4 = rand_p(IN4, H4, r)
Q4 = np.linalg.qr(np.column_stack([base4["Un"].ravel()] + [r.normal(size=H4 * H4) for _ in range(4)]))[0][:, 1:]  # ⟂ W_0 (в Un) и друг другу
def chain4(kind):
    S = []
    for j, t in enumerate(t4):  # радиальный рост (1 + 0,1 t)·W_0 и/или диффузия ⟂ W_0 в Un (её не масштабирую)
        c = 1 + .1 * t if kind in ("radial", "mixed") else 1.; p = {k: c * v for k, v in base4.items()}
        if kind in ("half", "mixed") and j: p["Un"] = p["Un"] + sum(Q4[:, q] * np.sqrt(5 * (t4[q + 1] - t4[q])) for q in range(j)).reshape(H4, H4)
        S.append({"kid": {"p": p, "t": t}})
    return S
g_h, g_r, g_m = (W.gamma_fit(chain4(k), "kid", IN4, H4) for k in ("half", "radial", "mixed"))
def perp_ls(d, b): return d - np.linalg.lstsq(b[:, None], d, rcond=None)[0][0] * b
Sm = chain4("mixed"); dp = [(t4[t] - t4[s], float(np.linalg.norm(perp_ls(cat_(Sm[t]["kid"]["p"]) - cat_(Sm[s]["kid"]["p"]), cat_(Sm[s]["kid"]["p"])))))
                            for s in range(5) for t in range(s + 1, 5)]
gm2 = float(np.polyfit(np.log([a for a, _ in dp]), np.log([b for _, b in dp]), 1)[0])
check("Т4а диффузия ⟂ W_0 и прошлым шагам: γ = γ⊥ = ½, ‖·⟂‖ = ‖·‖", abs(g_h["gamma"] - .5) < 1e-9 and abs(g_h["gamma_perp"] - .5) < 1e-9
      and all(abs(q["dist_perp"] - q["dist"]) < 1e-9 * q["dist"] for q in g_h["pairs"]), f"{g_h['gamma_perp']}")
check("Т4б чистый радиальный рост: γ = 1, ‖·⟂‖ / ‖·‖ < 1e-12", abs(g_r["gamma"] - 1) < 1e-9 and all(q["dist_perp"] < 1e-12 * q["dist"] for q in g_r["pairs"]))
g_d = W.gamma_fit([{"kid": {"p": base4, "t": 0}}, {"kid": {"p": {k: 2 * v for k, v in base4.items()}, "t": 3}}, chain4("half")[2], chain4("half")[3]], "kid", IN4, H4)
pp = [q for q in g_d["pairs"] if (q["s"], q["t"]) != (0, 1)]
check("Т4г точное удвоение W_1 = 2·W_0: ‖·⟂‖ пары (0, 1) — ровно 0, она не входит ни в одну подгонку (γ — по остальным, второй способ)",
      g_d["pairs"][0]["dist_perp"] == 0 and abs(g_d["gamma"] - float(np.polyfit(np.log([q["dt"] for q in pp]), np.log([q["dist"] for q in pp]), 1)[0])) < 1e-12
      and abs(g_d["gamma_perp"] - float(np.polyfit(np.log([q["dt"] for q in pp]), np.log([q["dist_perp"] for q in pp]), 1)[0])) < 1e-12, f"{g_d['pairs'][0]['dist_perp']}")
check("Т4в смесь: ‖·⟂‖ и γ⊥ — как у второго способа (lstsq, polyfit); γ⊥ ≠ γ", all(abs(q["dist_perp"] - b) < 1e-9 * b for q, (_, b) in zip(g_m["pairs"], dp))
      and abs(g_m["gamma_perp"] - gm2) < 1e-9 and abs(g_m["gamma_perp"] - g_m["gamma"]) > .05, f"γ {g_m['gamma']:.3f} γ⊥ {g_m['gamma_perp']:.3f}")

# Т5. Доля начала: cos к W_0, радиальный шаг ρ и прирост сверх него (р2 № 2)
W05 = rand_p(44, 12, r); m5 = {k: orth_to(r.normal(size=v.shape), v) for k, v in W05.items()}; cs = [1., 1.3, 1.9]
S5 = [{"kid": {"p": {k: c * W05[k] for k in W05}}, "twin": {"p": {k: W05[k] + t * m5[k] for k in W05}}} for t, c in enumerate(cs)]
o5 = W.start_share(S5, W05, 44, 12); A5, M5 = float((cat_(W05) ** 2).sum()), float((cat_(m5) ** 2).sum())
rho_t = lambda t: (t - 1) * M5 / (A5 + (t - 1) ** 2 * M5)
check("Т5 малыш c·W_0: доля c, cos 1, ρ = c_t/c_{t−1} − 1, прирост 0; близнец W_0 + t·m (m ⟂ W_0): доля 1, cos и ρ — по формуле, прирост −ρ; у первой строки ρ нет",
      "rho_step" not in o5[0] and all(abs(o5[t]["kid"] - cs[t]) < 1e-12 and abs(o5[t]["cos_W0"]["kid"] - 1) < 1e-12 and abs(o5[t]["twin"] - 1) < 1e-12
                                       and abs(o5[t]["cos_W0"]["twin"] - np.sqrt(A5 / (A5 + t * t * M5))) < 1e-12 for t in range(3))
      and all(abs(o5[t]["rho_step"]["kid"] - (cs[t] / cs[t - 1] - 1)) < 1e-12 and abs(o5[t]["excess"]["kid"]) < 1e-12
              and abs(o5[t]["rho_step"]["twin"] - rho_t(t)) < 1e-12 and abs(o5[t]["excess"]["twin"] + rho_t(t)) < 1e-12 for t in (1, 2)),
      f"{o5[2]['rho_step']} {o5[2]['excess']}")

# Т6. Лестница: сила сопоставления — среднее |ρ| пар сопоставления (р2 № 5); второй способ — C и m, перехваченные у hungarian
def stub(seed, H, IN=44):
    K._setH(H); n = gru.GRU(np.random.default_rng(seed))
    for k in ("Wz", "Wr", "Wn"): n.p[k] = n.p[k][:IN].copy()
    n.m = {k: np.zeros_like(v) for k, v in n.p.items()}; n.v = {k: np.zeros_like(v) for k, v in n.p.items()}
    return K.orient(n)
def train(n, steps, seed, codes, lr=1e-2):
    IN, H = W.dims(n.p); K._setH(H); r_ = np.random.default_rng(seed)
    for _ in range(steps):
        X, Y = K.batch(r_, list(r_.choice(codes, 16))); n.step(np.ascontiguousarray(X[:, :, :IN]), Y, np.ones(len(Y), np.float32), lr, 0.)
    return n
n6 = train(stub(30, 12), 80, 31, list(range(6))); p6 = {k: np.array(v) for k, v in n6.p.items()}
for i in (3, 8): p6["Wn"][:, i] = 0; p6["Un"][:, i] = 0; p6["bn"][i] = 0  # два постоянных нейрона (h ≡ 0)
pr6 = [K.batch(np.random.default_rng(32 + i), [0, 1, 2, 3, 4, 5] * 10, nd=1 + i % 7)[0] for i in range(6)]
pr6b = [K.batch(np.random.default_rng(42 + i), [0, 1, 2, 3, 4, 5] * 10, nd=1 + i % 7)[0] for i in range(6)]
CM = []; oh = W.hungarian; W.hungarian = lambda C: (lambda m: (CM.append((np.array(C), m)), m)[1])(oh(C))
try: L6 = W.truth_ladder(p6, pr6, pr6b, "msb", 44, 33, sig=(0., .5, 3.))
finally: W.hungarian = oh
live6 = W.acts(p6, pr6, "msb")[0].std(0) >= W.CONST; mr = [np.abs(C[np.arange(12), m]) for C, m in CM]
inv6 = np.argsort(W.rg(33, 77).permutation(12))  # правда сопоставления — тем же потоком, что в коде
diff6 = [j for j, (C, m) in enumerate(CM) if (m != inv6)[live6].any() and abs(mr[j].mean() - np.abs(C[np.arange(12), inv6]).mean()) > 1e-6]
check("Т6 σ = 0: |ρ| пар 1 у живых, у двух постоянных 0 (среднее 10/12); при σ 0,5 и 3 — среднее |C[i, m_i]| (второй способ) и по живым; есть σ, где m ≠ π⁻¹ у живых",
      len(CM) == 3 and len(diff6) > 0 and abs(L6[0]["matched_abs_rho_live_mean"] - 1) < 1e-9 and abs(L6[0]["matched_abs_rho_mean"] - 10 / 12) < 1e-9 and int((~live6).sum()) == 2
      and all(abs(L6[j]["matched_abs_rho_mean"] - mr[j].mean()) < 1e-12 and abs(L6[j]["matched_abs_rho_live_mean"] - mr[j][live6].mean()) < 1e-12 for j in range(3))
      and L6[1]["matched_abs_rho_live_mean"] < 1 - 1e-6, f"{L6[0]['matched_abs_rho_mean']:.4f} {L6[1]['matched_abs_rho_live_mean']:.4f}")

# Т7. Бутстреп CKA по пачкам (р2 № 6): точка — cka; повтор — пачки с возвратом (второй способ — сборка строк и cka)
pr7 = [np.zeros((3, 4, 1)), np.zeros((2, 5, 1)), np.zeros((4, 2, 1)), np.zeros((5, 3, 1)), np.zeros((1, 6, 1))]; n7 = sum(x.shape[0] * x.shape[1] for x in pr7)
hA7 = r.normal(size=(n7, 5)); hB7 = hA7 @ r.normal(size=(5, 7)) + .5 * r.normal(size=(n7, 7)); hB7[:12] += 3  # первая пачка сдвинута: центрирование важно
b7 = W.boot_cka(hA7, hB7, pr7, np.random.default_rng(5), B=6); off = np.cumsum([0] + [x.shape[0] * x.shape[1] for x in pr7]); r5 = np.random.default_rng(5); ok7 = True
for j in range(6):
    idx = r5.integers(0, 5, 5); rows = np.concatenate([np.arange(off[b], off[b + 1]) for b in idx])
    ok7 = ok7 and abs(b7["reps"][j] - W.cka(hA7[rows], hB7[rows])) < 1e-9
check("Т7а точка = cka(hA, hB); B повторов; каждый повтор = cka строк выбранных с возвратом пачек (зерно — то же)",
      abs(b7["point"] - W.cka(hA7, hB7)) < 1e-12 and b7["B"] == 6 and len(b7["reps"]) == 6 and b7["units"] == 5 and ok7 and len(set(b7["reps"])) > 1)

# Т8. run(): точка бутстрепа = cka_common М8; парная разность малыш − близнец — одно зерно на пару (р2 № 6)
dirs = [tempfile.mkdtemp(prefix=f"wd3_{i}_") for i in range(3)]
def save(n_k, n_t, d, day):
    n_k.fisher = None; n_k.ema = {k: v * 1.01 for k, v in n_k.p.items()}
    K.save(d, {"kid": n_k, "twin": n_t}, {"day": day, "stage": 5, "subj": 0}, None)
kk = train(stub(70, 12), 30, 71, list(range(6))); tt = train(stub(70, 12), 30, 72, list(range(6))); save(kk, tt, dirs[0], 10)
kk = train(kk, 30, 73, list(range(6))); tt = train(tt, 30, 74, list(range(6))); save(kk, tt, dirs[1], 20)
def grow_h(n, add, seed):
    """+add нейронов (новые веса — малые случайные, m и v — нули): пара 1 с ростом H, как kid5 → kid6."""
    g = np.random.default_rng(seed); IN, H = W.dims(n.p); H2 = H + add
    for d in ("p", "m", "v"):
        src = getattr(n, d)
        def pad(x, shape):
            o = (g.normal(0, .1, shape) if d == "p" else np.zeros(shape)).astype(np.float32); o[tuple(slice(0, q) for q in x.shape)] = x; return o
        for k in ("Wz", "Wr", "Wn"): src[k] = pad(src[k], (IN, H2))
        for k in ("Uz", "Ur", "Un"): src[k] = pad(src[k], (H2, H2))
        for k in ("bz", "br", "bn"): src[k] = pad(src[k], (H2,))
        src["Wo"] = pad(src["Wo"], (H2, src["Wo"].shape[1]))
    K._setH(H2); return n
kk = train(grow_h(kk, 3, 79), 30, 75, list(range(6))); tt = train(grow_h(tt, 3, 80), 30, 76, list(range(6))); save(kk, tt, dirs[2], 30)
BC = []; ob = W.boot_cka; W.boot_cka = lambda hA, hB, probes, rng, B=W.BOOT_B: (lambda st, o: (BC.append((st, o)), o)[1])(rng.bit_generator.state, ob(hA, hB, probes, rng, B))
try: o8 = W.run(dirs, K, n_probes=400, seed=44, do3f=False)  # 8 пачек: у бутстрепа по 2 пачкам лишь 3 исхода, квантили сливаются
finally: W.boot_cka = ob
ok8 = len(BC) == 4 and all(len(set(np.round(np.subtract(BC[2 * i][1]["reps"], BC[2 * i + 1][1]["reps"]), 12))) > 10 for i in range(2))
for i, pr in enumerate(o8["pairs"]):
    (sk, bk), (st_, bt) = BC[2 * i], BC[2 * i + 1]; dd = np.subtract(bk["reps"], bt["reps"]); md = pr["m8_kid_minus_twin"]
    ok8 = ok8 and sk == st_ and (i == 0 or sk != BC[0][0]) and all(abs(pr[w]["m8"]["boot_cka_common"]["point"] - pr[w]["m8"]["next"]["cka_common"]) < 1e-12 for w in ("kid", "twin"))
    ok8 = ok8 and abs(md["point"] - (bk["point"] - bt["point"])) < 1e-12 and abs(md["sd"] - np.std(dd, ddof=1)) < 1e-12
    ok8 = ok8 and all(abs(pr[w]["m8"]["boot_cka_common"]["sd"] - np.std(b_["reps"], ddof=1)) < 1e-12 for w, b_ in (("kid", bk), ("twin", bt)))
    ok8 = ok8 and abs(md["q025"] - np.quantile(dd, .025)) < 1e-12 and abs(md["q975"] - np.quantile(dd, .975)) < 1e-12 and pr["kid"]["m8"]["boot_cka_common"]["B"] == W.BOOT_B
check("Т8 у малыша и близнеца одной пары — одно состояние потока, у разных пар — разные; точка = cka_common (во второй паре H растёт 12 → 15); разность, ст. откл. и квантили — из повторов",
      ok8 and o8["pairs"][1]["grows_in_pair"] and not o8["pairs"][0]["grows_in_pair"], str(len(BC)))
print("ИТОГ: всё прошло" if not FAILS else "ИТОГ: сбои — " + ", ".join(FAILS))
