"""Самопроверка правок kid/wdiary.py после пилота WEIGHTS-01 (раунд проверяющего р1, № 2–5, 9, 11–14; до PREREG) на заглушках.
Положительные контроли с правдой по построению. Моя (автора), 16.12.2026. Обучение — не дольше 200 шагов, только как проверка кода.
Запуск: python3 kid/test_wdiary_r2.py — последняя строка «ИТОГ: всё прошло»."""
import json, os, shutil, sys, tempfile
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


def rand_p(IN, H, rng, C=10):
    s = lambda *sh: rng.normal(size=sh)
    return {"Wz": s(IN, H), "Uz": s(H, H), "bz": s(H), "Wr": s(IN, H), "Ur": s(H, H), "br": s(H), "Wn": s(IN, H), "Un": s(H, H), "bn": s(H),
            "Wo": s(H, C), "bo": s(C)}


def orth_to(x, *others):
    """x без проекций на others (по очереди, Грам — Шмидт)."""
    for o in others: x = x - (x * o).sum() / (o * o).sum() * o
    return x


r = np.random.default_rng(1); r2 = np.random.default_rng(101)  # r2 — для проверок, дописанных после мутантов (поток r не сдвигается)

# R1. М1 в единицах lr·√(Δt·N): точное значение по построению
p1 = rand_p(44, 12, r); lrs = (2e-3, 5e-3); dt = 3000
D1 = {k: (1 + i) * lrs[0] * np.sqrt(dt * v.size) * v / np.linalg.norm(v) for i, (k, v) in enumerate(p1.items())}
o1 = W.adam_units(D1, dt, lrs); Nall = sum(v.size for v in p1.values())
want_all = np.sqrt(sum((1 + i) ** 2 * v.size for i, v in enumerate(p1.values())) / Nall)
check("R1а М1/нуль Adam: матрица k — ровно (1 + номер) при lr_lo", all(abs(o1["at_lr_lo"][k] - (1 + i)) < 1e-12 for i, k in enumerate(p1)))
check("R1б всё вместе — √(Σ c²N / N_все) (второй способ); при lr_hi — в lr_hi/lr_lo раз меньше",
      abs(o1["at_lr_lo"]["all"] - want_all) < 1e-12 and abs(o1["at_lr_hi"]["all"] - want_all * lrs[0] / lrs[1]) < 1e-12 and o1["dt"] == dt)
check("R1в Δt = 0 — None, а не деление на ноль", W.adam_units(D1, 0, lrs)["at_lr_lo"]["all"] is None)

# R2. Размерность калибровочного подпространства — ранг явного базиса; уровень случая для IN 55, H 210
def gauge_basis(IN, H, C=10):
    rows = []
    shapes = {k: v.shape for k, v in rand_p(IN, H, np.random.default_rng(0), C).items()}
    def vec(upd):
        d = {k: np.zeros(s) for k, s in shapes.items()}; upd(d); return np.concatenate([d[k].ravel() for k in W.KEYS])
    for g in W.GATES:
        for lo, hi in wsym.blocks(IN):
            for i in range(H):
                def u(d, g=g, lo=lo, hi=hi, i=i): d["W" + g][lo:hi, i] = 1; d["b" + g][i] = -1
                rows.append(vec(u))
    for i in range(H):
        def u(d, i=i): d["Wo"][i, :] = 1
        rows.append(vec(u))
    rows.append(vec(lambda d: d["bo"].__setitem__(slice(None), 1)))
    return np.array(rows)
Bg = gauge_basis(44, 12)
check("R2а gauge_dim = ранг явного базиса направлений gauge_share (IN 44, H 12)", np.linalg.matrix_rank(Bg) == W.gauge_dim(44, 12) == len(Bg))
check("R2б при трёх блоках входа — 10H + 1 (IN 55, H 210: 2101)", len(wsym.blocks(55)) == 3 and W.gauge_dim(55, 210) == 2101)
NS = 3 * (55 * 210 + 210) + 210 * 10 + 10
Dz = {k: np.zeros(s) for k, s in {"Wz": (55, 210), "Uz": (210, 210), "bz": (210,), "Wr": (55, 210), "Ur": (210, 210), "br": (210,), "Wn": (55, 210),
      "Un": (210, 210), "bn": (210,), "Wo": (210, 10), "bo": (10,)}.items()}
Dz["Wz"][0, 0] = 1.
oz = W.m2_null(Dz, 55, 210, np.random.default_rng(2), reps=1)
check("R2в уровень случая share_S — k/N_S (≈ 0,0562 у проверяющего)", abs(oz["chance_S"] - 2101 / NS) < 1e-15 and abs(oz["chance_S"] - .0562) < 1e-3)
# второй способ для доли: проекция на базис наименьшими квадратами
Dr = rand_p(44, 12, r); x = np.concatenate([Dr[k].ravel() for k in W.KEYS]); coef, *_ = np.linalg.lstsq(Bg.T, x, rcond=None); proj = Bg.T @ coef
check("R2г доля gauge_share = ‖проекция на базис‖² / ‖Δ‖² (второй способ)", abs(W.gauge_share(Dr, 44)["share_all"] - (proj @ proj) / (x @ x)) < 1e-10)
sh = [W.gauge_share(rand_p(44, 12, r), 44)["share_S"] for _ in range(40)]
ch = W.m2_null(Dr, 44, 12, np.random.default_rng(3))["chance_S"]
check("R2д изотропный Δ: средняя доля ≈ уровню случая (40 повторов, в пределах 4 ст. ош.)", abs(np.mean(sh) - ch) < 4 * np.std(sh) / np.sqrt(40), f"{np.mean(sh):.4f} против {ch:.4f}")
Dg = {k: np.zeros_like(v) for k, v in Dr.items()}
for g in W.GATES:
    for lo, hi in wsym.blocks(44): c = r.normal(size=12); Dg["W" + g][lo:hi] += c; Dg["b" + g] -= c
og = W.m2_null(Dg, 44, 12, np.random.default_rng(4))
check("R2е чистый калибровочный Δ: доля 1, а со случайными знаками — меньше 0,5", abs(W.gauge_share(Dg, 44)["share_S"] - 1) < 1e-9 and og["signs_S"] < .5, f"{og['signs_S']:.3f}")
check("R2ё Δ = 0: нули М2 без деления на ноль (None)", W.m2_null({k: np.zeros_like(v) for k, v in Dr.items()}, 44, 12, np.random.default_rng(5))["signs_S"] is None)
# второй способ для нулей М2 (после мутантов n3, n4): те же случайные знаки (повтор потока), проекция на явный базис наименьшими квадратами
Dm = rand_p(44, 12, r2); Dm["Uz"] *= 3.  # U вне калибровки: share_S заметно больше share_all
om = W.m2_null(Dm, 44, 12, np.random.default_rng(6), reps=3); rr6 = np.random.default_rng(6); sS, sA = [], []
for _ in range(3):
    fl = {k: Dm[k] * np.where(rr6.random(Dm[k].shape) < .5, -1., 1.) for k in W.KEYS}
    x = np.concatenate([fl[k].ravel() for k in W.KEYS]); c_, *_ = np.linalg.lstsq(Bg.T, x, rcond=None); pj = Bg.T @ c_
    xs = np.concatenate([fl[k].ravel() for k in W.GKEYS]); sS.append(pj @ pj / (xs @ xs)); sA.append(pj @ pj / (x @ x))
check("R2ж нули М2 вторым способом: знаки по S и по всем (повтор потока, базис МНК); случай по всем — k/N_all (IN 55, H 210)",
      abs(om["signs_S"] - np.mean(sS)) < 1e-10 and abs(om["signs_all"] - np.mean(sA)) < 1e-10 and om["signs_S"] > 1.5 * om["signs_all"]
      and abs(oz["chance_all"] - 2101 / (NS + 3 * 210 * 210)) < 1e-15, f"{om['signs_S']:.4f} / {om['signs_all']:.4f}")

# R3. Базы М4: знак веса и знак p − ema
pa = rand_p(44, 12, r)
check("R3а Δ = +0,1·p: база sign(p) совпадает всюду; Δ = −0,1·p — нигде",
      W.m4_bases(pa, None, {k: .1 * v for k, v in pa.items()})["sign_p"]["agree"] == 1. and W.m4_bases(pa, None, {k: -.1 * v for k, v in pa.items()})["sign_p"]["agree"] == 0.)
dl = rand_p(44, 12, r); ema = {k: pa[k] - dl[k] for k in pa}
b3 = W.m4_bases(pa, ema, dl)
check("R3б Δ продолжает p − ema: база совпадает всюду; без тени — None", b3["sign_p_minus_ema"]["agree"] == 1. and W.m4_bases(pa, None, dl)["sign_p_minus_ema"] is None)

# R4. Перекрытие подпространств: точная половина по построению
H4 = 40; e = np.eye(H4); f = np.linalg.qr(r.normal(size=(H4, 10)))[0]; sv = np.arange(20, 10, -1.)
X4 = sum(sv[j] * np.outer(e[j], f[:, j]) for j in range(10)); Y4 = sum(sv[j] * np.outer(e[j + 5], f[:, j]) for j in range(10))
o4 = W.overlap(X4, Y4)
check("R4а верхние 10 левых: общие 5 из 10 — 0,5; правые одни — 1; случай — 10/H", abs(o4["left"] - .5) < 1e-9 and abs(o4["right"] - 1) < 1e-9 and o4["chance"] == 10 / H4)
o4b = W.overlap(X4, 3 * X4)
check("R4б X и 3X — перекрытие 1", abs(o4b["left"] - 1) < 1e-9 and abs(o4b["right"] - 1) < 1e-9)
ov = np.mean([W.overlap(r.normal(size=(H4, H4)), r.normal(size=(H4, H4)))["left"] for _ in range(20)])
check("R4в независимые гауссовы — около 10/H (0,15–0,35 при H 40)", .15 < ov < .35, f"{ov:.3f}")
pa4 = rand_p(44, 12, r); D4 = {k: 2 * v for k, v in pa4.items()}
s4 = W.m3_spec(pa4, D4)
o4t = W.overlap(X4.T, Y4.T)
check("R4д транспонированные (после мутанта o2): левые одни — 1, правые общие 5 из 10 — 0,5", abs(o4t["left"] - 1) < 1e-9 and abs(o4t["right"] - .5) < 1e-9)
e12 = np.eye(12); fq = np.linalg.qr(r2.normal(size=(12, 12)))[0]; sv12 = np.arange(20, 10, -1.); pa4e = rand_p(44, 12, r2); D4e = rand_p(44, 12, r2)
for g in W.GATES:
    pa4e["U" + g] = sum(sv12[j] * np.outer(e12[j], fq[:, j]) for j in range(10)); D4e["U" + g] = sum(sv12[j] * np.outer(e12[j + 2], fq[:, j]) for j in range(10))
s4e = W.m3_spec(pa4e, D4e)
check("R4е М3 (после мутанта o4): перекрытие ΔU с U_A, а не U_A с собой — общие 8 левых из 10 — 0,8, правые одни — 1",
      all(abs(s4e[g]["overlap"]["left"] - .8) < 1e-9 and abs(s4e[g]["overlap"]["right"] - 1) < 1e-9 for g in W.GATES))
check("R4г М3: ΔU = 2·U_A — перекрытие 1 у всех ворот, спектр U_A = спектр ΔU", all(abs(s4[g]["overlap"]["left"] - 1) < 1e-9 and abs(s4[g]["UA"]["top10"] - W.lowrank(D4["U" + g])["top10"]) < 1e-12 for g in W.GATES))

# R5. М5 без радиальной составляющей
pa5 = rand_p(44, 12, r); n1, n2 = {}, {}
for k, v in pa5.items():
    a_ = orth_to(r.normal(size=v.shape), v); b_ = orth_to(r.normal(size=v.shape), v, a_); n1[k], n2[k] = a_, b_
pb5 = {k: pa5[k] + 3 * pa5[k] + n1[k] for k in pa5}; pc5 = {k: pb5[k] + 2 * pb5[k] + n2[k] for k in pa5}  # р2 № 1: второй день растёт к W_B
o5 = W.m5_radial(pa5, pb5, pc5, np.random.default_rng(6)); raw5 = W.m5(pa5, pb5, pc5, 44)["all_raw"]
check("R5а (р2 № 1) рост к W_A, затем к W_B, + ортогональный шум (n2 ⟂ W_A, n1): сырой косинус > 0,5, без радиальной — 0 (матрицы и всё)",
      raw5 > .5 and abs(o5["all"]) < 1e-9 and all(abs(o5[k]) < 1e-9 for k in W.KEYS), f"{raw5:.3f}, {o5['all']:.2e}")
pb5b = {k: pa5[k] + .5 * pa5[k] + n1[k] for k in pa5}; pc5b = {k: pb5b[k] + .3 * pa5[k] + n1[k] for k in pa5}
o5b = W.m5_radial(pa5, pb5b, pc5b, np.random.default_rng(7))
def perp_ls(d, b):  # второй способ: коэффициент проекции — lstsq на один столбец
    d, b = np.asarray(d, np.float64).ravel(), np.asarray(b, np.float64).ravel(); return d - np.linalg.lstsq(b[:, None], d, rcond=None)[0][0] * b
cs_ = lambda x, y: float(x @ y / np.linalg.norm(x) / np.linalg.norm(y)); cat_ = lambda d: np.concatenate([np.asarray(d[k], np.float64).ravel() for k in W.KEYS])
d1b, d2b = {k: pb5b[k] - pa5[k] for k in pa5}, {k: pc5b[k] - pb5b[k] for k in pa5}
e5 = {k: cs_(perp_ls(d1b[k], pa5[k]), perp_ls(d2b[k], pb5b[k])) for k in W.KEYS}; e5all = cs_(perp_ls(cat_(d1b), cat_(pa5)), perp_ls(cat_(d2b), cat_(pb5b)))
check("R5б (р2 № 1) одна нерадиальная часть дважды: без радиальной — как у второго способа (d1 ⟂ W_A, d2 ⟂ W_B), а не 1 (проекция на W_A); нуль знаков — около 0",
      abs(o5b["all"] - e5all) < 1e-9 and all(abs(o5b[k] - e5[k]) < 1e-9 for k in W.KEYS) and e5all < .95
      and abs(o5b["signs_null_all"]) < 4 / np.sqrt(sum(v.size for v in pa5.values())), f"{o5b['all']:.4f} {e5all:.4f} {o5b['signs_null_all']:.4f}")

# R6. γ: точные ½ и 1 по построению
IN6, H6 = 44, 8; t6 = [0, 3, 7, 20, 41]; base6 = rand_p(IN6, H6, r); Q = np.linalg.qr(r.normal(size=(H6 * H6, 4)))[0]
def chain6(kind):
    S = []; cur = {k: v.copy() for k, v in base6.items()}
    for j, t in enumerate(t6):
        if j:
            dt_ = t - t6[j - 1]
            step = Q[:, j - 1] * np.sqrt(5 * dt_) if kind == "half" else Q[:, 0] * 5 * dt_
            cur = {k: v.copy() for k, v in cur.items()}; cur["Un"] = cur["Un"] + step.reshape(H6, H6)
        S.append({"kid": {"p": cur, "t": t}})
    return S
g_half, g_one = W.gamma_fit(chain6("half"), "kid", IN6, H6), W.gamma_fit(chain6("one"), "kid", IN6, H6)
check("R6а ортогональные приращения с ‖Δ‖² ∝ Δt — γ = ½ (и по U_n); 10 пар", abs(g_half["gamma"] - .5) < 1e-9 and abs(g_half["gamma_Un"] - .5) < 1e-9 and len(g_half["pairs"]) == 10)
check("R6б дрейф по одному направлению с ‖Δ‖ ∝ Δt — γ = 1", abs(g_one["gamma"] - 1) < 1e-9 and abs(g_one["gamma_Un"] - 1) < 1e-9)

# R7. Рождение и доля начала
import kid2 as K2
IN7, H7 = 44, 12; oldIH = (K2.IN, K2.H); W0 = W.birth(K, IN7, H7); rr = np.random.default_rng(1)
g7 = lambda a, b: rr.normal(0, a ** -.5, (a, b)).astype(np.float32)
want7 = {"Wz": g7(IN7, H7), "Uz": g7(H7, H7), "bz": np.zeros(H7), "Wr": g7(IN7, H7), "Ur": g7(H7, H7), "br": np.zeros(H7), "Wn": g7(IN7, H7), "Un": g7(H7, H7),
         "bn": np.zeros(H7), "Wo": g7(H7, 10), "bo": np.zeros(10)}
check("R7а W_0 = GRU(default_rng(1)) при IN, H рождения (второй способ — те же вызовы normal), бит в бит; IN и H модуля возвращены",
      all(np.array_equal(W0[k], np.asarray(want7[k], np.float64)) for k in W.KEYS) and (K2.IN, K2.H) == oldIH)
ort = orth_to(np.concatenate([r.normal(size=W0[k].size) for k in W.KEYS]), np.concatenate([W0[k].ravel() for k in W.KEYS]))
cut = np.cumsum([0] + [W0[k].size for k in W.KEYS]); Pk = {k: W0[k] + ort[cut[i]:cut[i + 1]].reshape(W0[k].shape) for i, k in enumerate(W.KEYS)}
S7 = [{"kid": {"p": Pk}, "twin": {"p": {k: 2 * v for k, v in W0.items()}}}, {"kid": {"p": W0}, "twin": {"p": W0}}]
o7 = W.start_share(S7, W0, IN7, H7)
check("R7б W_0 + ортогональное — доля 1; 2·W_0 — 2; cos(малыш − W_0, близнец − W_0) = 0; без сдвига — None",
      abs(o7[0]["kid"] - 1) < 1e-9 and abs(o7[0]["twin"] - 2) < 1e-12 and abs(o7[0]["cos_kid_twin_from_W0"]) < 1e-9 and o7[1]["cos_kid_twin_from_W0"] is None)

# R8. М3ф по задачам: замыкание «все большие R держат», выбор и проверка на разных наборах, худшая задача
pa8 = {k: np.asarray(v, np.float64) for k, v in rand_p(44, 12, r).items()}; pb8 = {k: v.astype(np.float32) for k, v in rand_p(44, 12, r).items()}
seq = []; seen8 = []; SS8, SC8 = {}, {}
def fake_accs(p, S, order):
    seen8.append("s" if S is SS8 else "c" if S is SC8 else "?"); return seq.pop(0)
B_ = {"t1": .9, "t2": .8}
sel = [B_, {"t1": .5, "t2": .8}, {"t1": .9, "t2": .8}, {"t1": .9, "t2": .75}, {"t1": .91, "t2": .8}, {"t1": .9, "t2": .8}, {"t1": .9, "t2": .8}]
Bc = {"t1": .92, "t2": .8}
con = [Bc, {"t1": .5, "t2": .8}, Bc, Bc, {"t1": .85, "t2": .8}, Bc, Bc]
seq[:] = sel + con + [{"t1": .3, "t2": .2}] + [{"t1": .5, "t2": .8}, Bc, {"t1": .9, "t2": .8}, Bc, Bc, {"t1": .92, "t2": .77}]  # нуль остатка: R 4 и 8 по 3
orig = W.accs; W.accs = fake_accs
try: o8 = W.m3f_task({k: pa8[k][:12, :12] if k[0] == "U" else pa8[k] for k in pa8}, pb8, SS8, SC8, "msb", np.random.default_rng(8))
finally: W.accs = orig
check("R8а сетка при H 12 — 0, 1, 2, 4, 8 и полный 12", o8["grid"] == [0, 1, 2, 4, 8, 12])
check("R8б R = 1 держит, R = 2 нет, дальше держат — ранг 4, а не 1 (замыкание); худшая на R = 2 — t2",
      o8["select"]["func_rank"] == 4 and o8["select"]["rows"][2]["worst"] == "t2" and not o8["select"]["rows"][2]["holds"] and o8["select"]["rows"][1]["holds"])
check("R8в проверка на другом наборе: на R = 4 не держит (0,07 > 0,02), её ранг — 8; перемешанный — от базы проверочного набора, 0,62",
      o8["confirm"]["holds_at_select_rank"] is False and o8["confirm"]["func_rank"] == 8 and abs(o8["shuffled_full_max_dev"] - .62) < 1e-12)
check("R8е (после мутанта f3) выбор — на Ssel (база и 6 рангов), проверка и перемешанный — на Scon", "".join(seen8) == "s" * 7 + "c" * 14, "".join(seen8))
rn8 = o8["resid_null"]
check("R8з (р2 № 3) нуль остатка: два верхних узла ниже H (4, 8), по 3 повтора на проверочном наборе, отклонение — от его базы",
      [x["R"] for x in rn8] == [4, 8] and np.allclose(rn8[0]["max_dev"], [.42, 0, .02], rtol=0, atol=1e-12) and np.allclose(rn8[1]["max_dev"], [0, 0, .03], rtol=0, atol=1e-12)
      and rn8[0]["holds"] == [False, True, True] and rn8[1]["holds"] == [True, True, False], str(rn8))
check("R8г отклонение 0,01 на R = 4 держит (допуск 0,02)", o8["select"]["rows"][3]["R"] == 4 and o8["select"]["rows"][3]["holds"] and abs(o8["select"]["rows"][3]["max_dev"] - .01) < 1e-12)

seq[:] = [B_, B_, B_, B_, B_, {"t1": .92, "t2": .8}, B_] + [B_] * 7 + [B_] + [B_] * 6; W.accs = fake_accs
try: o8b = W.m3f_task({k: pa8[k][:12, :12] if k[0] == "U" else pa8[k] for k in pa8}, pb8, {}, {}, "msb", np.random.default_rng(9))
finally: W.accs = orig
check("R8д граница: отклонение 0,02 (во float — чуть больше) держит", o8b["select"]["rows"][4]["holds"] and o8b["select"]["func_rank"] == 0)
# B(R) по значению (после мутанта f8): ΔU полного ранга, усечение вторым способом — SVD в тесте
UW = []; owu = W.with_U; pc8 = {k: pa8[k][:12, :12] if k[0] == "U" else pa8[k] for k in pa8}
W.with_U = lambda pb, pa_c, newU: (UW.append({g: np.array(v) for g, v in newU.items()}), owu(pb, pa_c, newU))[1]; W.accs = lambda p, S, order: dict(B_)
try: W.m3f_task(pc8, pb8, SS8, SC8, "msb", np.random.default_rng(10))
finally: W.accs, W.with_U = orig, owu
def svd_trunc(D, R):
    u, s, vt = np.linalg.svd(D); return (u[:, :R] * s[:R]) @ vt[:R]
D8 = {g: np.asarray(pb8["U" + g][:12, :12], np.float64) - pc8["U" + g] for g in W.GATES}
check("R8ж B(R) = U_A + ΔU, усечённое ровно до R сетки (SVD в тесте), на выборе и на проверке",
      len(UW) == 19 and all(np.allclose(UW[j][g], pc8["U" + g] + svd_trunc(D8[g], R), rtol=0, atol=1e-9) for j, R in enumerate([0, 1, 2, 4, 8, 12]) for g in W.GATES)
      and all(np.array_equal(UW[6 + j][g], UW[j][g]) for j in range(6) for g in W.GATES), str(len(UW)))
r10 = np.random.default_rng(10); ok8 = all(np.allclose(UW[12][g], pc8["U" + g] + r10.permutation(D8[g].ravel()).reshape(12, 12), rtol=0, atol=1e-12) for g in W.GATES)
for j, R in enumerate([4, 4, 4, 8, 8, 8]):  # тот же поток: перемешивание, затем остатки (числа перемешанного контроля — как во втором пилоте)
    nr_ = {g: float(np.sqrt((np.linalg.svd(D8[g], compute_uv=False)[R:] ** 2).sum())) for g in W.GATES}
    E_ = {g: r10.normal(size=(12, 12)) for g in W.GATES}
    for g in W.GATES:
        E_[g] = E_[g] * (nr_[g] / np.linalg.norm(E_[g])); res_ = D8[g] - svd_trunc(D8[g], R)
        ok8 = ok8 and np.allclose(UW[13 + j][g], pc8["U" + g] + svd_trunc(D8[g], R) + E_[g], rtol=0, atol=1e-9) and abs(cs_(E_[g].ravel(), res_.ravel())) < .5
check("R8и (р2 № 3) перемешанный — первым из потока; остаток — случайный, норма ‖ΔU − ΔU_R‖ по SVD, к U_A + ΔU_R (поток и значения вторым способом)", ok8)

# R9. М3ф по задачам на настоящей сети: ΔU ранга 2 — ранг ≤ 2 на обоих наборах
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
n9 = train(stub(20, 12), 60, 21, list(range(6))); pA9 = {k: np.array(v) for k, v in n9.p.items()}; pB9 = {k: np.array(v) for k, v in pA9.items()}
for g in W.GATES: pB9["U" + g] = (pA9["U" + g] + .5 * np.outer(r.normal(size=12), r.normal(size=12)) + .5 * np.outer(r.normal(size=12), r.normal(size=12))).astype(np.float32)
Ssel9 = {"cur3": [K.batch(np.random.default_rng(22), [3] * 40, nd=d) for d in range(4, 8)], "old1": [K.batch(np.random.default_rng(23), [1] * 160, nd=10)]}
Scon9 = {"cur3": [K.batch(np.random.default_rng(24), [3] * 40, nd=d) for d in range(4, 8)], "old1": [K.batch(np.random.default_rng(25), [1] * 160, nd=10)]}
o9 = W.m3f_task(W.common(pA9, 44, 12), pB9, Ssel9, Scon9, "msb", np.random.default_rng(26))
check("R9 ΔU ранга 2: ранг ≤ 2 на выборе и проверке; на полном ранге отклонение 0", o9["select"]["func_rank"] <= 2 and o9["confirm"]["func_rank"] <= 2
      and o9["confirm"]["holds_at_select_rank"] and o9["select"]["rows"][-1]["max_dev"] == 0., f"{o9['select']['func_rank']}, {o9['confirm']['func_rank']}")

# R10. М9: фильтр живых нейронов
h10 = r.normal(size=(300, 8)); h10[:, 2] = .5; h10[:, 5] = .5
hT10 = h10.copy(); hT10[:, 6] = .5; hU10 = r.normal(size=(300, 8))
res10, m10_, _ = W.m9(h10, hT10, hU10, np.zeros(300, int), np.zeros(300, int), [(0, 4), (4, 8)], np.random.default_rng(27))
check("R10а постоянные: у малыша 2 и 5, у близнеца ещё 6 — const 2 и 3; живых пар 3 и 2; тождественных среди живых — 1",
      res10["const_K"] == 2 and res10["const_T"] == 3 and res10["n_live_by_block"] == {"0-3": 3, "4-7": 2}
      and res10["ident_live_by_block"] == {"0-3": 1., "4-7": 1.}, f"{res10['n_live_by_block']}")
check("R10б CKA минус необученная — разность (второй способ) в М9 и М8",
      abs(res10["cka_minus_untrained"] - (W.cka(h10, hT10) - W.cka(h10, hU10))) < 1e-12
      and abs(W.m8(h10, hT10, hU10)["cka_minus_untrained"] - (W.cka(h10, hT10[:, :8]) - W.cka(h10, hU10[:, :8]))) < 1e-12)

# R11. Лестница возмущений с правдой от кода
n11 = train(stub(30, 12), 80, 31, list(range(6))); p11 = {k: np.array(v) for k, v in n11.p.items()}
pr11 = [K.batch(np.random.default_rng(32 + i), [0, 1, 2, 3, 4, 5] * 10, nd=1 + i % 7)[0] for i in range(6)]
pr11b = [K.batch(np.random.default_rng(42 + i), [0, 1, 2, 3, 4, 5] * 10, nd=1 + i % 7)[0] for i in range(6)]
seen = []; oacts = W.acts
W.acts = lambda p, probes, order: (seen.append("1" if probes is pr11 else "2" if probes is pr11b else "?"), oacts(p, probes, order))[1]
try: L = W.truth_ladder(p11, pr11, pr11b, "msb", 44, 33, sig=(0., .1, 1.))
finally: W.acts = oacts
check("R11в сопоставление — на пробах 1, ответы — на пробах 2 (у сети и у каждой копии)", "".join(seen) == "12" + "12" * 3, "".join(seen))
check("R11а σ = 0: восстановление живых 1, ответы те же, М10 ≈ 0", L[0]["recovered_live"] == 1. and L[0]["answers_agree"] > .99 and L[0]["m10_aligned"] < 1e-6,
      f"{L[0]['recovered_live']}, {L[0]['answers_agree']}, {L[0]['m10_aligned']:.2e}")
check("R11б σ растёт — М10 растёт, восстановление не растёт", L[0]["m10_aligned"] < L[1]["m10_aligned"] < L[2]["m10_aligned"]
      and L[2]["recovered_live"] <= L[0]["recovered_live"], str([(x["recovered_live"], round(x["m10_aligned"], 3)) for x in L]))

p11d = {k: np.array(v) for k, v in p11.items()}
for i in (3, 8): p11d["Wn"][:, i] = 0; p11d["Un"][:, i] = 0; p11d["bn"][i] = 0  # кандидат tanh(0) = 0, h₀ = 0 — нейрон всегда 0
Ld = W.truth_ladder(p11d, pr11, pr11b, "msb", 44, 33, sig=(0.,)); nd = int((W.acts(p11d, pr11, "msb")[0].std(0) < W.CONST).sum())
check("R11г (после мутанта l4) два постоянных нейрона: общее восстановление < 1 (их можно переставить), живых — 1",
      nd == 2 and Ld[0]["recovered"] < 1 and Ld[0]["recovered_live"] == 1., f"{nd}, {Ld[0]['recovered']:.3f}")

# R13. Наборы М3ф по задачам и точное усечение
S13 = W.acc_sets_task(K, [3, 4], 54, n=40)
shp = {k: [(X.shape[0], X.shape[1]) for X, _ in v] for k, v in S13.items()}
check("R13а наборы: задача предмета — длины 4–7 по n/4, прежние 24 — n на 10 цифрах", list(S13) == ["cur3", "cur4"] + [f"old{f}" for f in range(24)]
      and shp["cur3"] == [(4, 10), (5, 10), (6, 10), (7, 10)] and all(shp[f"old{f}"] == [(10, 40)] for f in range(24))
      and all(set(Y.tolist()) <= set(range(10)) for _, Y in S13["old0"]), str(shp["cur3"]))
code13 = lambda X: sorted(set(np.flatnonzero(X[0, :, 20:].sum(0))))
check("R13б в наборе задачи — только её код (второй способ — входы)", code13(S13["cur4"][2][0]) == [4] and code13(S13["old7"][0][0]) == [7])
D13 = r.normal(size=(9, 9))
check("R13в полный ранг — сам Δ точно; ниже — усечение SVD", np.array_equal(W.trunc_full(D13, 9), D13) and np.array_equal(W.trunc_full(D13, 3), W.trunc(D13, 3)))

# R14. Необученная сеть с масштабом входа IN
oldIH = (K2.IN, K2.H); u14 = W.untrained_in(K, 40, 12, 20); rr14 = np.random.default_rng(20)
check("R14 untrained_in(40, 12): форма и масштаб IN 40 (второй способ — normal(0, 40^-½)), IN и H модуля возвращены",
      W.dims(u14) == (40, 12) and np.array_equal(u14["Wz"], rr14.normal(0, 40 ** -.5, (40, 12)).astype(np.float32)) and (K2.IN, K2.H) == oldIH)

# R12. run(): ключи без точки, тип дня, свои потоки на пару и меру; рост входа в последней паре (IN 42 → 44)
dirs = [tempfile.mkdtemp(prefix=f"wd2_{i}_") for i in range(3)]
def save(n_k, n_t, d, day):
    IN, H = W.dims(n_k.p); K._setH(H)
    mem = [(np.ascontiguousarray(X[:, :, :IN]), Y) for X, Y in (K.batch(np.random.default_rng(50 + day + i), [0, 1, 2] * 4) for i in range(30))]
    n_k.fisher = None; n_k.consolidate(mem, np.random.default_rng(60 + day)); n_k.ema = {k: v * 1.01 for k, v in n_k.p.items()}
    K.save(d, {"kid": n_k, "twin": n_t}, {"day": day, "stage": 5, "subj": 0}, None)
def grow_in(n, rows, seed):
    """+rows строк входа (W_z, W_r, W_n; m, v — нули): рост входа без роста H."""
    g = np.random.default_rng(seed)
    for d in ("p", "m", "v"):
        src = getattr(n, d)
        for k in ("Wz", "Wr", "Wn"): src[k] = np.concatenate([src[k], (g.normal(0, .1, (rows, src[k].shape[1])) if d == "p" else np.zeros((rows, src[k].shape[1]))).astype(np.float32)])
    return n
kk = train(stub(70, 12, 42), 30, 71, list(range(6))); tt = train(stub(70, 12, 42), 30, 72, list(range(6))); save(kk, tt, dirs[0], 10)
kk = train(kk, 30, 73, list(range(6))); tt = train(tt, 30, 74, list(range(6))); save(kk, tt, dirs[1], 20)
kk = train(grow_in(kk, 2, 75), 30, 76, list(range(6))); tt = train(grow_in(tt, 2, 77), 30, 78, list(range(6))); save(kk, tt, dirs[2], 30)
for d, add in zip(dirs, (0, 500, 1500)):  # у близнеца свой счёт шагов (после мутантов y4, q8): Δt близнеца = Δt малыша + разность прибавок
    fm = os.path.join(d, "meta.json"); m_ = json.load(open(fm, encoding="utf-8")); m_["twin_t"] = int(m_["kid_t"]) + add
    json.dump(m_, open(fm, "w", encoding="utf-8"), ensure_ascii=False)
calls = {"rg": [], "sets": []}; org, oset = W.rg, W.acc_sets_task
W.rg = lambda seed, *k: (calls["rg"].append((seed, *k)), org(seed, *k))[1]
W.acc_sets_task = lambda K_, cur, seed, n=W.N_T: (calls["sets"].append((list(cur), seed)), oset(K_, cur, seed, n))[1]
try: o3 = W.run(dirs, K, n_probes=100, seed=44)
finally: W.rg, W.acc_sets_task = org, oset
o2 = W.run(dirs[:2], K, n_probes=100, seed=44); o3n = W.run(dirs, K, n_probes=100, seed=44, do3f=False)
pk = o3["pairs"][0]["kid"]
check("R12а пара: day_a, day_b, рост входа без роста H, предмет; ключи без точки равны старым",
      (o3["pairs"][1]["day_a"], o3["pairs"][1]["day_b"], o3["pairs"][1]["grows_in_pair"], o3["pairs"][0]["grows_in_pair"]) == (20, 30, True, False)
      and pk["m4"]["frac_abs_gt_0p5"] == pk["m4"]["frac_abs_gt_0.5"] and pk["m8"]["next"]["frac_rho_ge_0p9"] == pk["m8"]["next"]["frac_rho_ge_0.9"])
check("R12б нули пары: Adam (lr близнеца — 1e-3), базы М4 (тень есть), спектр М3; М5 без радиальной; γ, доля начала, лестница",
      pk["nulls"]["adam_units"]["at_lr_lo"]["all"] is not None and o3["pairs"][0]["twin"]["nulls"]["adam_units"]["lr"] == [1e-3, 1e-3]
      and pk["nulls"]["adam_units"]["lr"] == [.6457e-3, .7385e-3] and pk["nulls"]["m4_bases"]["sign_p_minus_ema"] is not None
      and set(pk["nulls"]["m3_spec"]) == set(W.GATES) and "radial" in o3["triples"][0]["kid"] and o3["gamma"]["kid"]["gamma"] is not None
      and len(o3["start"]["rows"]) == 3 and len(o3["truth_ladder"]["rows"]) == len(W.LADDER_SIG) and "m3f_task" in pk)
want_rg = []
for i in range(2):
    for wi in range(2): want_rg += [(44, 3, i, wi), (44, 4, i, wi), (44, 2, i, wi), (44, 8, i), (44, 31, i, wi), (44, 32, i, wi)]  # (44, 8, i) — бутстреп CKA, одно зерно на пару (р2 № 6)
want_rg += [(44, 5, 0, 0), (44, 5, 0, 1), (44, 9, 0), (44, 9, 1), (44, 9, 2), (44, 77)]
check("R12в потоки: (мера, пара, кто) — каждый свой, в порядке кода; наборы М3ф выбора и проверки — разные зёрна, предмет B",
      calls["rg"] == want_rg and calls["sets"] == [(list(range(22)), 8044), (list(range(22)), 9044), (list(range(24)), 8045), (list(range(24)), 9045)],  # F у B: 22, затем 24
      f"{calls['rg'][:6]}… {calls['sets']}")
check("R12г свой поток: контроли пары 1 не зависят от флага М3ф, контроль М9 снимка 1 — от длины цепочки",
      o3["pairs"][1]["kid"]["m3"] == o3n["pairs"][1]["kid"]["m3"] and o3["pairs"][1]["kid"]["m4"] == o3n["pairs"][1]["kid"]["m4"]
      and o3["pairs"][1]["kid"]["nulls"]["m2"] == o3n["pairs"][1]["kid"]["nulls"]["m2"]
      and o3["same_day"][1]["m9"]["random_perm_abs_rho"] == o2["same_day"][1]["m9"]["random_perm_abs_rho"]
      and o3["pairs"][0]["kid"]["m3f_task"] == o2["pairs"][0]["kid"]["m3f_task"])
sA, sB, sC = (W.snap(d) for d in dirs); cA, cB, cC = (W.common(x["kid"]["p"], 42, 12) for x in (sA, sB, sC))
pr2 = W.make_probes(K, W.open_codes(sA["meta"], 22), 100, 44 + 7000)
check("R12д второй способ: ответы малыш↔близнец — на пробах зерна +7000; cos(Δ, W_A); спектр U_A; М5 без радиальной; γ — на блоке первого снимка",
      abs(o3["same_day"][0]["m9"]["answers_agree_sep"] - float((W.acts(sA["kid"]["p"], pr2, "msb")[1] == W.acts(sA["twin"]["p"], pr2, "msb")[1]).mean())) < 1e-15
      and abs(pk["nulls"]["cos_delta_wa"]["all"] - W.cos(W.cat(W.sub(cB, cA)), W.cat(cA))) < 1e-12
      and pk["nulls"]["m3_spec"]["n"]["UA"] == W.lowrank(cA["Un"])
      and o3["triples"][0]["kid"]["radial"] == W.m5_radial(cA, cB, cC, np.random.default_rng([44, 5, 0, 0]))
      and abs([q for q in o3["gamma"]["kid"]["pairs"] if (q["s"], q["t"]) == (0, 2)][0]["dist"] - W.norm(W.sub(cC, cA))) < 1e-9)
tk = [x["kid"]["t"] for x in (sA, sB, sC)]; g02 = lambda who: [q for q in o3["gamma"][who]["pairs"] if (q["s"], q["t"]) == (0, 2)][0]["dt"]
check("R12ж Δt — свой у каждого (у близнеца +500 и +1500 шагов): γ и нули Adam", g02("kid") == tk[2] - tk[0] and g02("twin") == tk[2] - tk[0] + 1500
      and pk["nulls"]["adam_units"]["dt"] == tk[1] - tk[0] and o3["pairs"][0]["twin"]["nulls"]["adam_units"]["dt"] == tk[1] - tk[0] + 500)
check("R12е малыш и близнец — разные потоки контролей", o3["pairs"][0]["kid"]["m3"]["z"]["gauss"] != o3["pairs"][0]["twin"]["m3"]["z"]["gauss"])
for d in dirs: shutil.rmtree(d, ignore_errors=True)

print("ИТОГ: всё прошло" if not FAILS else f"ИТОГ: сбои — {', '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
