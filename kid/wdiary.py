"""ВЕСА-1, WEIGHTS-01: дневник весов малыша — меры М1–М10 замысла (experiments/2026-12-16_WEIGHTS-01/README.md, §4) по цепочке снимков одной жизни.

    python3 kid/wdiary.py --json out.json [--probes 2000] [--seed 16122028] снимок1 снимок2 …   (папки с state.npz и meta.json, по порядку жизни)

Окружение — как у учебного дня (KID_CELL=gru, KID_ORDER, KID_TASKS, NOAH_SUBJ — наибольший предмет цепочки): задачи проб и их правда
берутся из kid/kid2.py и kid/noah.py (kid2.batch, kid2.FAM). Счёт — на внешней площадке (задание gha_par/weights01_*.sh); в сессии —
только самопроверка kid/test_wdiary.py на заглушках.

Что считается. Пара соседних снимков A → B (день d → d+1) — на общем блоке: первые IN_A строк входа и первые H_A нейронов (рост дописывает
новые в конец, старые сохраняют номера — README §3). Для малыша (kid) и близнеца (twin):
- М1 сдвиг: ‖ΔX‖_F / ‖X_A‖_F по матрицам — сырой и после калибровки (wsym.gauge_fix); по нейронам — норма сдвига всех параметров нейрона
  (входы: столбцы W_g, U_g и b_g; выходы: строки U_g и W_o; диагональ U_g — один раз) против их нормы у A, по блокам роста.
- М2 калибровочная доля: ‖Π_G Δ‖² / ‖Δ‖², Π_G — ортогональная проекция на калибровочные направления (см. gauge_share). Знаменатель —
  параметры, которых касается калибровка (share_S), и все параметры (share_all).
- М3 низкий ранг ΔU_g (g ∈ z, r, n): доля энергии 10 верхних сингулярных чисел и эффективный ранг (Σσ²)²/Σσ⁴; рядом — гауссова матрица той
  же формы и ΔU с перемешанными элементами.
- М3ф функциональный ранг: наименьший R из {0, 1, 2, 4, 8, 16, 32, 64}, при котором B с общим блоком U_g = U_g^A + усечение ΔU_g до ранга R
  (все три ворот сразу) держит точность в пределах 0,01 на двух группах: текущий предмет B на длинах 4–7 и прежние 24 на 10 цифрах. Рядом —
  точность при ΔU с перемешанными элементами (полный ранг). Если ни один R не держит — «> 64».
- М4 идёт или бродит: a = m̂ / (√v̂ + ε) у A (Adam kid2.RNN.step: β 0,9 и 0,999, ε 1e-8, поправка на t); доля |a| > 0,5; доля координат,
  где знак −a совпал со знаком сдвига A → B (без веса и с весом |Δ|); рядом — a, перемешанная внутри каждой матрицы.
- М6 стоят ли важные координаты: Спирмен ρ(F, |Δ|) и S_F = (ΣF·Δ² / ΣF) / (ΣΔ² / N) по координатам общего блока. F — Фишер EWC малыша у A
  (у близнеца его нет) и Фишер по пробам из кода у обоих (40 пачек открытых кодов, квадрат градиента kid/gru.py с обрезкой; не consolidate —
  см. probe_fisher). Малыш и близнец различаются EWC, lr, данными и сном вместе: разница М6 между ними — не одно EWC (р1 № 10).
- М8 роли по дням: активности h_t нейронов A и B на одних пробах (все шаги всех проб): корреляция нейрона i с самим собой; доля ρ ≥ 0,9;
  венгерское сопоставление по |ρ| (H_A нейронов A против всех H_B нейронов B) — доля тождественных пар; линейная CKA. Рядом — необученная
  сеть той же формы, что B (зерно своё).
Тройка A → B → C: М5 — косинус Δ_{A→B} и Δ_{B→C} по матрицам на общем блоке A (сырой и после калибровки); уровень блуждания — 2/√N.
Каждый снимок: М7 — нормы ‖X‖_F всех матриц (и по блокам роста), с kid_t; М9 — малыш против близнеца в тот же день: венгерское
сопоставление по |ρ|, доля тождественных пар и средний |ρ| пары по блокам роста, совпадение ответов на пробах; рядом — необученная сеть
и случайная перестановка; М10 — ‖κ(малыш) − κ(π·близнец)‖ / ‖κ(малыш)‖, π и знаки — из М9 (знак — знак ρ пары), κ — gauge_fix; рядом —
сырое ‖малыш − близнец‖ / ‖малыш‖ и после калибровки без перестановки.
Пробы — свои зёрна (не наборы ворот школы и не проверка учителя): задачи, открытые у A (коды до min(stage, F − 1) включительно), длины 1–7.
"""
import argparse, ast, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wsym

KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")
GATES = ("z", "r", "n")
GKEYS = ("Wz", "bz", "Wr", "br", "Wn", "bn", "Wo", "bo")  # параметры, которых касается калибровка
RANKS = (0, 1, 2, 4, 8, 16, 32, 64)
TOL3F = .01
sig = lambda x: 1 / (1 + np.exp(-x))  # как kid/gru.py


# ---------- снимки ----------

def snap(path):
    """Снимок без окружения модулей: веса, m, v (и F, A, ema, если есть) из state.npz в своём dtype; meta.json."""
    z = np.load(os.path.join(path, "state.npz")); meta = json.load(open(os.path.join(path, "meta.json"), encoding="utf-8"))
    out = {"meta": meta, "path": path}
    for who in ("kid", "twin"):
        d = {"p": {k: z[f"{who}.{k}"] for k in KEYS}, "m": {k: z[f"{who}.m.{k}"] for k in KEYS},
             "v": {k: z[f"{who}.v.{k}"] for k in KEYS}, "t": int(meta[who + "_t"])}
        if f"{who}.F.Wo" in z.files: d["F"] = {k: z[f"{who}.F.{k}"] for k in KEYS}; d["A"] = {k: z[f"{who}.A.{k}"] for k in KEYS}
        if f"{who}.ema.Wo" in z.files: d["ema"] = {k: z[f"{who}.ema.{k}"] for k in KEYS}
        out[who] = d
    return out


def dims(p):
    """(IN, H) по формам: W_z — IN × H."""
    return int(p["Wz"].shape[0]), int(p["Uz"].shape[0])


def common(p, IN, H, f64=True):
    """Общий блок: первые IN строк входа и первые H нейронов. f64 — копия в float64 (меры по весам)."""
    out = {}
    for k, a in p.items():
        if k[0] == "W" and k != "Wo": x = a[:IN, :H]
        elif k[0] == "U": x = a[:H, :H]
        elif k[0] == "b" and k != "bo": x = a[:H]
        elif k == "Wo": x = a[:H]
        else: x = a
        out[k] = np.asarray(x, np.float64) if f64 else x
    return out


def sub(pb, pa):
    return {k: pb[k] - pa[k] for k in pa}


def norm(d, keys=KEYS):
    return float(np.sqrt(sum(float((d[k] ** 2).sum()) for k in keys)))


def meta_bounds(meta):
    """Границы роста из meta.json снимка (раунд проверяющего WEIGHTS-01 р1, № 7): цепочка без kid5 иначе теряет блоки.
    grown — удвоение H (dup.double: прежние H/2 нейронов, новые в конец); grows — +k нейронов в конец на каждой ступени."""
    b = set(); g = meta.get("grown"); gs = meta.get("grows") or {}
    if isinstance(g, dict) and isinstance(g.get("kid"), dict): b.add(int(g["kid"]["H"]) // 2)
    if isinstance(gs, str): gs = ast.literal_eval(gs)
    for v in gs.values(): b.add(int(v["kid"]["H"]) - int(v["k"]))
    return b


def hblocks(chainH, H):
    """Блоки роста внутри первых H нейронов: границы — размеры H по цепочке (0–89, 90–179, …)."""
    b = sorted({0, *[h for h in chainH if h <= H], H}); return [(b[i], b[i + 1]) for i in range(len(b) - 1)]


# ---------- М1, М2, М3, М5, М7 — по весам ----------

def neuron_move(pa, pb):
    """М1 по нейронам: (‖Δθ_j‖, ‖θ_j у A‖) — все параметры нейрона j; диагональ U_g входит один раз."""
    H = pa["Uz"].shape[0]; d2 = np.zeros(H); a2 = np.zeros(H)
    for g in GATES:
        for k in ("W" + g, "U" + g):
            D = pb[k] - pa[k]; d2 += (D ** 2).sum(0); a2 += (pa[k] ** 2).sum(0)
        D = pb["U" + g] - pa["U" + g]; d2 += (D ** 2).sum(1) - np.diag(D) ** 2; a2 += (pa["U" + g] ** 2).sum(1) - np.diag(pa["U" + g]) ** 2
        D = pb["b" + g] - pa["b" + g]; d2 += D ** 2; a2 += pa["b" + g] ** 2
    D = pb["Wo"] - pa["Wo"]; d2 += (D ** 2).sum(1); a2 += (pa["Wo"] ** 2).sum(1)
    return np.sqrt(d2), np.sqrt(a2)


def quant(x):
    x = np.asarray(x, np.float64)
    return {"n": int(x.size), "q10": float(np.quantile(x, .1)), "q50": float(np.median(x)), "q90": float(np.quantile(x, .9)), "mean": float(x.mean())} if x.size else {"n": 0}


def m1(pa, pb, IN, blocks):
    ka, kb = wsym.gauge_fix(pa, IN), wsym.gauge_fix(pb, IN)
    rel = lambda a, b, k: float(np.linalg.norm(b[k] - a[k]) / max(np.linalg.norm(a[k]), 1e-300))
    dn, an = neuron_move(pa, pb); r = dn / np.maximum(an, 1e-300)
    return {"raw": {k: rel(pa, pb, k) for k in KEYS}, "fixed": {k: rel(ka, kb, k) for k in KEYS},
            "all_raw": norm(sub(pb, pa)) / norm(pa), "all_fixed": norm(sub(kb, ka)) / norm(ka),
            "neuron_rel": {f"{lo}-{hi - 1}": quant(r[lo:hi]) for lo, hi in blocks}}


def gauge_share(D, IN):
    """М2. Калибровочные направления (README §2; wsym.gauge_fix): e_{g,B,i} — W_g[B, i] = 1 и b_g[i] = −1 (g ∈ z, r, n; B — блок входа
    из wsym.blocks); u_i — W_o[i, :] = 1; w — b_o = 1. У одного (g, i) три направления делят координату b_g[i]: матрица Грама
    G_kl = |B_k|·δ_kl + 1, s_k = ⟨D, e_k⟩ = Σ_{r∈B_k} D_W[r, i] − D_b[i], ‖Π_G D‖² = sᵀ G⁻¹ s. Направления разных (g, i), строк W_o и b_o
    друг другу ортогональны. Шаг градиента (с обрезкой по норме и без) ортогонален G — доля 0; чистый калибровочный сдвиг — доля 1."""
    bl = wsym.blocks(IN); Ginv = np.linalg.inv(np.diag([float(hi - lo) for lo, hi in bl]) + 1.)
    num = 0.
    for g in GATES:
        S = np.stack([D["W" + g][lo:hi].sum(0) - D["b" + g] for lo, hi in bl])
        num += float((S * (Ginv @ S)).sum())
    C = D["Wo"].shape[1]
    num += float((D["Wo"].sum(1) ** 2).sum()) / C + float(D["bo"].sum() ** 2) / C
    den_s, den_all = norm(D, GKEYS) ** 2, norm(D) ** 2
    return {"share_S": num / den_s if den_s > 0 else None, "share_all": num / den_all if den_all > 0 else None}


def lowrank(D):
    s = np.linalg.svd(D, compute_uv=False); e = s ** 2; tot = e.sum()
    if tot == 0: return {"top10": None, "eff_rank": None, "sv_head": [0.] * 5}
    return {"top10": float(e[:10].sum() / tot), "eff_rank": float(tot ** 2 / (e ** 2).sum()), "sv_head": [float(x) for x in s[:5]]}


def m3(pa, pb, rng):
    out = {}
    for g in GATES:
        D = pb["U" + g] - pa["U" + g]
        out[g] = {"delta": lowrank(D), "gauss": lowrank(rng.normal(size=D.shape)), "shuffled": lowrank(rng.permutation(D.ravel()).reshape(D.shape))}
    return out


def cos(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float((a * b).sum() / (na * nb)) if na > 0 and nb > 0 else None


def m5(pa, pb, pc, IN):
    d1, d2 = sub(pb, pa), sub(pc, pb)
    ka, kb, kc = (wsym.gauge_fix(x, IN) for x in (pa, pb, pc)); f1, f2 = sub(kb, ka), sub(kc, kb)
    cat = lambda d: np.concatenate([d[k].ravel() for k in KEYS])
    return {"raw": {k: cos(d1[k], d2[k]) for k in KEYS}, "fixed": {k: cos(f1[k], f2[k]) for k in KEYS},
            "all_raw": cos(cat(d1), cat(d2)), "all_fixed": cos(cat(f1), cat(f2)),
            "chance_2_over_sqrtN": {k: float(2 / np.sqrt(d1[k].size)) for k in KEYS}}


def m7(p, blocks):
    p = {k: np.asarray(v, np.float64) for k, v in p.items()}
    return {"all": {k: float(np.linalg.norm(p[k])) for k in KEYS},
            "Un_by_block": {f"{lo}-{hi - 1}": float(np.linalg.norm(p["Un"][lo:hi, lo:hi])) for lo, hi in blocks}}


# ---------- М4, М6 — по состоянию Adam и Фишеру ----------

def adam_dir(m, v, t):
    """a = m̂ / (√v̂ + ε) — шаг kid2.RNN.step без lr (β 0,9 и 0,999, ε 1e-8, поправка на t)."""
    return {k: (np.asarray(m[k], np.float64) / (1 - .9 ** t)) / (np.sqrt(np.asarray(v[k], np.float64) / (1 - .999 ** t)) + 1e-8) for k in m}


def sign_agree(a, D):
    """Доля координат, где знак −a совпал со знаком Δ (координаты с a ≠ 0 и Δ ≠ 0); и та же доля с весом |Δ|."""
    x = np.concatenate([(-a[k]).ravel() for k in KEYS]); y = np.concatenate([D[k].ravel() for k in KEYS])
    ok = (x != 0) & (y != 0); same = np.sign(x[ok]) == np.sign(y[ok]); w = np.abs(y[ok])
    return {"n": int(ok.sum()), "agree": float(same.mean()) if ok.any() else None, "agree_w": float((same * w).sum() / w.sum()) if ok.any() else None}


def m4(m, v, t, IN, H, D, rng):
    a = common(adam_dir(m, v, t), IN, H)
    big = np.concatenate([np.abs(a[k]).ravel() for k in KEYS])
    perm = {k: rng.permutation(a[k].ravel()).reshape(a[k].shape) for k in KEYS}
    fr = float((big > .5).mean())
    return {"frac_abs_gt_0.5": fr, "frac_abs_gt_0p5": fr, "pred": sign_agree(a, D), "shuffled": sign_agree(perm, D)}


def rankdata(x):
    """Ранги со средним для равных (как scipy.stats.rankdata, method='average')."""
    x = np.asarray(x); o = np.argsort(x, kind="mergesort"); xs = x[o]; r = np.empty(len(x), np.float64)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]: j += 1
        r[o[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    return r


def spearman(x, y):
    rx, ry = rankdata(x), rankdata(y); rx -= rx.mean(); ry -= ry.mean(); d = np.sqrt((rx ** 2).sum() * (ry ** 2).sum())
    return float((rx * ry).sum() / d) if d > 0 else None


def m6(F, D):
    """М6. Перестановочный нуль ρ (WEIGHTS-01, четвёртый пилот): при случайной перестановке одной из двух неизменных выборок
    E ρ = 0 и Var ρ = 1/(n − 1) точно — для корреляции Пирсона любых двух выборок, значит, и рангов со средними для равных;
    z_perm = ρ·√(n − 1)."""
    f = np.concatenate([np.asarray(F[k], np.float64).ravel() for k in KEYS]); d2 = np.concatenate([D[k].ravel() ** 2 for k in KEYS])
    sf = ((f * d2).sum() / f.sum()) / (d2.sum() / d2.size) if f.sum() > 0 and d2.sum() > 0 else None
    rho = spearman(f, np.sqrt(d2)); n = int(f.size)
    return {"spearman_F_absD": rho, "S_F": float(sf) if sf is not None else None, "n": n,
            "z_perm": float(rho * np.sqrt(n - 1)) if rho is not None and n > 1 else None}


def fisher_batches(K, rng, codes, nb=40, bs=32):
    """40 пачек по 32 примера задач codes, длины 1–TRAIN_D (kid2.batch) — пробы для Фишера."""
    return [K.batch(rng, list(rng.choice(codes, bs))) for _ in range(nb)]


def probe_fisher(p, K, batches):
    """Фишер по пробам из кода: среднее по 40 пачкам открытых кодов (длины 1–TRAIN_D) квадрата градиента kid/gru.py (обрезка по норме 5),
    веса примеров — единицы. Это не то же, что kid2.RNN.consolidate: там 25 пачек повтора (DREAMFRESH: коды и длины памяти) и сумма
    делится на 40 (kid2.py:96–103; р1 № 10). Спирмен и S_F к масштабу F нечувствительны. Сеть — GRU с весами p (dtype снимка), ориентация kid2.orient; H модуля ставится по p (ERRORS № 411)."""
    IN, H = dims(p); K._setH(H)
    net = K.orient(K._net()(np.random.default_rng(0))); net.p = {k: p[k] for k in KEYS}
    f = {k: np.zeros(np.shape(p[k]), np.float64) for k in KEYS}
    for X, Y in batches:
        g, _ = net.grads(np.ascontiguousarray(X[:, :, :IN]), Y, np.ones(len(Y), np.float32))
        for k in f: f[k] += np.asarray(g[k], np.float64) ** 2
    return {k: v / len(batches) for k, v in f.items()}


# ---------- прямой проход и пробы ----------

def fwd(p, X, order, keep=False):
    """GRU kid/gru.py (fwd) с ориентацией kid2.orient (msb — цифры от старшей: X[::-1]); тот же порядок операций и dtype весов.
    Возвращает вероятности и (keep) список h_t по шагам. H — по форме U_z, без общего состояния модуля."""
    if order == "msb": X = np.ascontiguousarray(X[::-1])
    h = np.zeros((X.shape[1], p["Uz"].shape[0]), p["Uz"].dtype); hs = []
    for t in range(X.shape[0]):
        x = X[t]; z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        n = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"]); h = (1 - z) * n + z * h
        if keep: hs.append(h)
    zz = h @ p["Wo"] + p["bo"]; zz -= zz.max(1, keepdims=True); P = np.exp(zz); P /= P.sum(1, keepdims=True)
    return P, hs


def acts(p, probes, order):
    """Активности всех шагов всех проб: (Σ T·n) × H, float64; и ответы (argmax) по пробам."""
    IN = dims(p)[0]; H_, ans = [], []
    for X in probes:
        P, hs = fwd(p, np.ascontiguousarray(X[:, :, :IN]), order, keep=True)
        H_.append(np.concatenate(hs).astype(np.float64)); ans.append(P.argmax(1))
    return np.concatenate(H_), np.concatenate(ans)


def make_probes(K, codes, n, seed):
    """Пробы для мер по активностям: n последовательностей задач codes, длины 1–7 (пачки по 50, длина — своя у пачки)."""
    r = np.random.default_rng(seed); out = []
    for _ in range(max(1, n // 50)):
        X, _ = K.batch(r, list(r.choice(codes, 50)), nd=int(r.integers(1, 8))); out.append(X)
    return out


def acc_sets(K, cur, seed):
    """Наборы М3ф: текущий предмет на длинах 4–7 (по 100 на длину) и прежние 24 на 10 цифрах (по 150)."""
    r = np.random.default_rng(seed)
    return {"cur": [K.batch(r, [f] * 100, nd=d) for f in cur for d in range(4, 8)], "old": [K.batch(r, [f] * 150, nd=10) for f in range(24)]}


def accs(p, S, order):
    IN = dims(p)[0]; out = {}
    for g, sets in S.items():
        ok = n = 0
        for X, Y in sets: P, _ = fwd(p, np.ascontiguousarray(X[:, :, :IN]), order); ok += int((P.argmax(1) == Y).sum()); n += len(Y)
        out[g] = ok / n if n else None
    return out


def trunc(D, R):
    if R == 0: return np.zeros_like(D)
    U, s, Vt = np.linalg.svd(D, full_matrices=False); return (U[:, :R] * s[:R]) @ Vt[:R]


def with_U(pb, pa_c, newU):
    """Копия весов B (полных, dtype снимка), у которой общий блок U_g заменён на newU[g] (float64 → dtype B)."""
    q = {k: np.array(v) for k, v in pb.items()}; H = pa_c["Uz"].shape[0]
    for g in GATES: q["U" + g][:H, :H] = newU[g].astype(q["U" + g].dtype)
    return q


def m3f(pa_c, pb, S, order, rng):
    """М3ф: ΔU_g на общем блоке; B(R) = B с U_g^A + усечение ΔU_g до ранга R. Порог — |acc(B(R)) − acc(B)| ≤ 0,01 на обеих группах."""
    H = pa_c["Uz"].shape[0]; D = {g: np.asarray(pb["U" + g][:H, :H], np.float64) - pa_c["U" + g] for g in GATES}
    base = accs(pb, S, order); rows = []; first = None
    for R in RANKS:
        a = accs(with_U(pb, pa_c, {g: pa_c["U" + g] + trunc(D[g], R) for g in GATES}), S, order)
        ok = all(abs(a[k] - base[k]) <= TOL3F + 1e-12 for k in base if base[k] is not None); rows.append({"R": R, **a, "holds": ok})
        if ok and first is None: first = R
    sh = accs(with_U(pb, pa_c, {g: pa_c["U" + g] + rng.permutation(D[g].ravel()).reshape(D[g].shape) for g in GATES}), S, order)
    return {"base": base, "rows": rows, "func_rank": first if first is not None else "> 64", "shuffled_full": sh}


# ---------- М8, М9, М10 — сопоставление нейронов ----------

CONST = 1e-6  # нейрон с ст. откл. активности ниже — постоянный: его корреляция — шум округления (h во float32), ставится 0


def corr(A, B):
    """Корреляции Пирсона столбцов A (n × a) и B (n × b); у постоянного нейрона (ст. откл. < CONST) — 0."""
    A = A - A.mean(0); B = B - B.mean(0); sa = np.sqrt((A ** 2).mean(0)); sb = np.sqrt((B ** 2).mean(0)); ca, cb = sa < CONST, sb < CONST
    C = (A.T @ B) / len(A) / np.outer(np.where(ca, 1., sa), np.where(cb, 1., sb)); C[ca, :] = 0; C[:, cb] = 0
    return C


def cka(A, B):
    A = A - A.mean(0); B = B - B.mean(0); num = np.linalg.norm(B.T @ A) ** 2; den = np.linalg.norm(A.T @ A) * np.linalg.norm(B.T @ B)
    return float(num / den) if den > 0 else None


def hungarian(C):
    """Сопоставление строк столбцам по наибольшей сумме |ρ| (scipy.optimize.linear_sum_assignment)."""
    from scipy.optimize import linear_sum_assignment
    r, c = linear_sum_assignment(-np.abs(C)); m = np.full(C.shape[0], -1); m[r] = c; return m


def m8(hA, hB, hU):
    """hA (n × H_A), hB (n × H_B) — одни пробы; hU — необученная сеть той же формы, что B."""
    HA = hA.shape[1]; out = {}
    for name, Y in (("next", hB), ("untrained", hU)):
        C = corr(hA, Y); diag = np.array([C[i, i] for i in range(HA)]); m = hungarian(C)
        live = (hA.std(0) >= CONST) & (Y.std(0)[m] >= CONST)  # пары, где оба нейрона не постоянны: у постоянного сопоставление произвольно
        out[name] = {"self_rho": quant(diag), "frac_rho_ge_0.9": float((diag >= .9).mean()), "ident": float((m == np.arange(HA)).mean()),
                     "ident_live": float((m == np.arange(HA))[live].mean()) if live.any() else None, "n_live": int(live.sum()),
                     "matched_abs_rho": quant(np.abs(C[np.arange(HA), m])), "cka_all": cka(hA, Y), "cka_common": cka(hA, Y[:, :HA])}
    for name in ("next", "untrained"): out[name]["frac_rho_ge_0p9"] = out[name]["frac_rho_ge_0.9"]
    a_, b_ = out["next"]["cka_common"], out["untrained"]["cka_common"]
    out["cka_minus_untrained"] = a_ - b_ if a_ is not None and b_ is not None else None  # смещение линейной CKA конечной выборки (р1, ответ 3)
    out["const_A"] = int((hA.std(0) < CONST).sum()); out["const_B"] = int((hB.std(0) < CONST).sum())
    return out


def m9(hK, hT, hU, ansK, ansT, blocks, rng):
    """Малыш против близнеца в тот же день (H одинаковы): сопоставление, тождественные пары по блокам, ответы; контроли."""
    H = hK.shape[1]; C = corr(hK, hT); m = hungarian(C); idx = np.arange(H)
    rp = rng.permutation(H)
    res = {"ident_by_block": {f"{lo}-{hi - 1}": float((m[lo:hi] == idx[lo:hi]).mean()) for lo, hi in blocks},
           "matched_abs_rho_by_block": {f"{lo}-{hi - 1}": quant(np.abs(C[idx[lo:hi], m[lo:hi]])) for lo, hi in blocks},
           "ident_abs_rho_by_block": {f"{lo}-{hi - 1}": quant(np.abs(C[idx[lo:hi], idx[lo:hi]])) for lo, hi in blocks},
           "answers_agree": float((ansK == ansT).mean()), "cka": cka(hK, hT),
           "random_perm_abs_rho": quant(np.abs(C[idx, rp]))}
    CU = corr(hK, hU); mu = hungarian(CU)
    res["untrained"] = {"matched_abs_rho": quant(np.abs(CU[idx, mu])), "cka": cka(hK, hU)}
    live = (hK.std(0) >= CONST) & (hT.std(0)[m] >= CONST)  # как М8: у постоянного нейрона сопоставление произвольно (р1 № 9)
    res["ident_live_by_block"] = {f"{lo}-{hi - 1}": (float((m[lo:hi] == idx[lo:hi])[live[lo:hi]].mean()) if live[lo:hi].any() else None) for lo, hi in blocks}
    res["n_live_by_block"] = {f"{lo}-{hi - 1}": int(live[lo:hi].sum()) for lo, hi in blocks}
    res["const_K"] = int((hK.std(0) < CONST).sum()); res["const_T"] = int((hT.std(0) < CONST).sum())
    res["cka_minus_untrained"] = res["cka"] - res["untrained"]["cka"] if res["cka"] is not None and res["untrained"]["cka"] is not None else None
    sign = np.where(C[idx, m] < 0, -1, 1)
    return res, m, sign


def m10(pk, pt, perm, sign, IN):
    """‖κ(малыш) − κ(π·близнец)‖ / ‖κ(малыш)‖; π, знаки — из М9 (нейрон i выровненного близнеца = его нейрон perm[i] со знаком sign[i])."""
    pk = {k: np.asarray(v, np.float64) for k, v in pk.items()}; pt = {k: np.asarray(v, np.float64) for k, v in pt.items()}
    al = wsym.transform(pt, perm, sign); kk, ka, kt = wsym.gauge_fix(pk, IN), wsym.gauge_fix(al, IN), wsym.gauge_fix(pt, IN)
    return {"aligned_fixed": norm(sub(ka, kk)) / norm(kk), "raw": norm(sub(pt, pk)) / norm(pk), "fixed_noperm": norm(sub(kt, kk)) / norm(kk)}


# ---------- правки после пилота (WEIGHTS-01 р1, № 2–5, 9, 11–14; до PREREG) ----------

LR_EFF = {"kid": (0.6457e-3, 0.7385e-3), "twin": (1e-3, 1e-3)}  # среднеквадратичный lr суток: ‖Δ‖ блуждания ∝ √Σlr² (р2 № 4)
# Средний lr по коду (noah.py: день 1e-3·(1 − 0,5 i/DAY)·(1,2 при mood > 0), ночь 5e-4; DAY = NIGHT, kid2.py:42; близнец — 1e-3 днём и ночью).
RANKS_T = (0, 1, 2, 4, 8, 16, 32, 64, 128, 160, 192, 224)  # узлы 160–224 — р2 № 3  # М3ф по задачам; к сетке добавляется полный ранг H_A (пилот: сетка до 64 цензурировала 10 строк из 14)
TOL_T = .02  # допуск М3ф на задачу
N_T = 400    # примеров на задачу в каждом наборе М3ф (текущий предмет — по 100 на длину 4–7; прежние 24 — 10 цифр)
LADDER_SIG = (0., .02, .05, .1, .2, .5, 1.)
RESID_REPS = 3  # нуль М3ф: случайный остаток той же нормы (р2 № 3)
BOOT_B = 100  # бутстреп CKA М8 по пачкам проб (р2 № 6)


def rg(seed, *k):
    """Свой поток случайных чисел на пару (снимок) и меру (р1 № 11): контроли пары не зависят от состава цепочки и флагов."""
    return np.random.default_rng([int(seed), *[int(x) for x in k]])


def cat(d, keys=KEYS):
    return np.concatenate([np.asarray(d[k], np.float64).ravel() for k in keys])


def radial(D, P):
    """Δ без радиальной составляющей: Δ − (⟨Δ, P⟩ / ‖P‖²)·P."""
    pp = float((P * P).sum()); return D - (float((D * P).sum()) / pp) * P if pp > 0 else D


def adam_units(D, dt, lrs):
    """М1 в единицах нуля «Adam на шуме» ‖Δ‖ ≈ lr·√(Δt·N) (р1 № 2): по матрицам и всё вместе, при двух границах lr."""
    out = {"lr": [float(x) for x in lrs], "dt": int(dt)}
    for name, lr in zip(("at_lr_lo", "at_lr_hi"), lrs):
        z = lr * np.sqrt(dt) if dt > 0 else 0.
        out[name] = {k: (float(np.linalg.norm(D[k]) / (z * np.sqrt(D[k].size))) if z > 0 else None) for k in KEYS}
        out[name]["all"] = float(norm(D) / (z * np.sqrt(sum(D[k].size for k in KEYS)))) if z > 0 else None
    return out


def gauge_dim(IN, H):
    """Размерность калибровочного подпространства gauge_share: 3 ворот × блоки входа × H, строки W_o (H) и b_o (1); при трёх блоках — 10H + 1."""
    return (3 * len(wsym.blocks(IN)) + 1) * H + 1


def m2_null(D, IN, H, rng, reps=5, mc=199):
    """Нули М2 (р1 № 4): уровень случая k/N для изотропного Δ и доля при случайных знаках тех же |Δ| (среднее по первым reps).
    Монте-Карло (WEIGHTS-01, четвёртый пилот): mc выборок случайных знаков — первые reps те же, что прежде, дальше тот же поток;
    mc_ge_* — сколько выборок не меньше наблюдённой доли; p = (1 + mc_ge)/(1 + mc) — точное p перестановочного теста знаков."""
    k = gauge_dim(IN, H); nS = sum(D[x].size for x in GKEYS); nA = sum(D[x].size for x in KEYS)
    fl = [gauge_share({x: D[x] * np.where(rng.random(D[x].shape) < .5, -1., 1.) for x in KEYS}, IN) for _ in range(max(reps, mc))]
    mean = lambda key, n: float(np.mean([f[key] for f in fl[:n]])) if all(f[key] is not None for f in fl[:n]) else None  # Δ = 0 — доли нет
    out = {"chance_S": k / nS, "chance_all": k / nA, "k": int(k), "signs_S": mean("share_S", reps), "signs_all": mean("share_all", reps), "mc_B": int(mc)}
    obs = gauge_share(D, IN)
    for key, s in (("share_S", "S"), ("share_all", "all")):
        v = [f[key] for f in fl[:mc]]
        if obs[key] is None or any(x is None for x in v): out.update({f"mc_ge_{s}": None, f"mc_max_{s}": None, f"mc_sd_{s}": None}); continue
        out.update({f"mc_ge_{s}": int(sum(x >= obs[key] for x in v)), f"mc_max_{s}": float(max(v)), f"mc_sd_{s}": float(np.std(v))})
    return out


def m4_bases(pa, ema_a, D):
    """Базы М4 (р1 № 3): знак самого веса (радиальный рост) и знак p_A − ema_A (тень 0,999 — сдвиг примерно за последние 1000 шагов)."""
    out = {"sign_p": sign_agree({k: -pa[k] for k in KEYS}, D)}
    out["sign_p_minus_ema"] = sign_agree({k: -(pa[k] - ema_a[k]) for k in KEYS}, D) if ema_a is not None else None
    c = float((cat(D) * cat(pa)).sum() / (cat(pa) ** 2).sum())  # общий радиальный коэффициент (р2 № 2)
    out["sign_p_perp"] = sign_agree({k: -pa[k] for k in KEYS}, {k: D[k] - c * pa[k] for k in KEYS})
    out["radial_coef"] = c
    return out


def overlap(X, Y, r=10):
    """Средний квадрат косинусов главных углов между верхними r-мерными подпространствами (левыми и правыми) X и Y."""
    ux, _, vx = np.linalg.svd(X); uy, _, vy = np.linalg.svd(Y); r = min(r, X.shape[0], X.shape[1])
    return {"left": float(((ux[:, :r].T @ uy[:, :r]) ** 2).sum() / r),
            "right": float(((vx[:r] @ vy[:r].T) ** 2).sum() / r), "chance": float(r / X.shape[0])}


def m3_spec(pa, D):
    """М3 рядом со спектром самой U_A и перекрытием верхних 10 подпространств ΔU и U_A (р1 № 3)."""
    return {g: {"UA": lowrank(pa["U" + g]), "overlap": overlap(D["U" + g], pa["U" + g])} for g in GATES}


def nulls_pair(pa, pb, ema_a, IN, H, dt, lrs, seed, i, wi):
    D = sub(pb, pa)
    return {"adam_units": adam_units(D, dt, lrs),
            "cos_delta_wa": {**{k: cos(D[k], pa[k]) for k in KEYS}, "all": cos(cat(D), cat(pa))},
            "m2": m2_null(D, IN, H, rg(seed, 2, i, wi)), "m4_bases": m4_bases(pa, ema_a, D), "m3_spec": m3_spec(pa, D)}


def m5_radial(pa, pb, pc, rng):
    """М5 без радиальной составляющей (р1 № 3): у каждого дня своя — d1 ⟂ W_A, d2 ⟂ W_B (р2 № 1: проекция d2 на W_A оставляла
    рост второго дня вдоль d1⊥ и смещала меру вверх); по матрицам и всё вместе; нуль — случайные знаки второго сдвига."""
    d1, d2 = sub(pb, pa), sub(pc, pb); out = {}
    for k in KEYS: out[k] = cos(radial(d1[k], pa[k]), radial(d2[k], pb[k]))
    x, y, a, b = cat(d1), cat(d2), cat(pa), cat(pb); x, y = radial(x, a), radial(y, b)
    out["all"] = cos(x, y); out["signs_null_all"] = cos(x, y * np.where(rng.random(y.shape) < .5, -1., 1.))
    out["chance_2_over_sqrtN_all"] = float(2 / np.sqrt(x.size))
    # Нуль случайных знаков второго сдвига (WEIGHTS-01, четвёртый пилот): cos(x, ε∘y) = Σ ε_i x_i y_i / (‖x‖‖y‖), E = 0,
    # ст. откл. s = √(Σ x_i² y_i²) / (‖x‖‖y‖); по Хёфдингу P(cos ≥ z·s) ≤ exp(−z²/2) при любых |x_i|, |y_i|.
    nx, ny = float(np.linalg.norm(x)), float(np.linalg.norm(y))
    s = float(np.sqrt(((x * y) ** 2).sum())) / (nx * ny) if nx > 0 and ny > 0 else None
    out["sd_signs_all"] = s; out["z_all"] = (out["all"] / s) if s and out["all"] is not None else None
    return out


def gamma_fit(S, who, IN0, H0):
    """Сдвиг по всем парам снимков s < t на общем блоке первого снимка; γ — наклон log‖W_t − W_s‖ на log(t − s) (½ — диффузия, 1 — дрейф; р1 № 2б).
    Пары с общими отрезками зависимы — γ описательный."""
    pts = []
    for s in range(len(S)):
        for t in range(s + 1, len(S)):
            ps, pt = common(S[s][who]["p"], IN0, H0), common(S[t][who]["p"], IN0, H0)
            d = cat(sub(pt, ps)); a = cat(ps)
            pts.append({"s": s, "t": t, "dt": int(S[t][who]["t"] - S[s][who]["t"]), "dist": norm(sub(pt, ps)),
                        "dist_Un": float(np.linalg.norm(pt["Un"] - ps["Un"])), "dist_perp": float(np.linalg.norm(radial(d, a)))})  # р2 № 10
    ok = [q for q in pts if q["dt"] > 0 and q["dist"] > 0 and q["dist_Un"] > 0 and q["dist_perp"] > 0]
    def fit(key):
        if len(ok) < 2: return None
        x = np.log([q["dt"] for q in ok]); y = np.log([q[key] for q in ok])
        return float(np.polyfit(x, y, 1)[0]) if np.ptp(x) > 0 else None
    return {"pairs": pts, "gamma": fit("dist"), "gamma_Un": fit("dist_Un"), "gamma_perp": fit("dist_perp")}


def birth(K, IN0, H0):
    """W_0 = GRU(default_rng(1)) при IN0, H0: с этих весов начали малыш и близнец (kid2.py:211; orient весов не меняет). Общее состояние
    модуля (IN, H) ставится и возвращается (ERRORS № 411)."""
    import kid2
    old = (kid2.IN, kid2.H); kid2.IN = int(IN0); K._setH(H0)
    try: n = K._net()(np.random.default_rng(1)); return {k: np.asarray(n.p[k], np.float64) for k in KEYS}
    finally: kid2.IN = old[0]; K._setH(old[1])


def start_share(S, W0, IN0, H0):
    """Доля начала ⟨W_t, W_0⟩ / ‖W_0‖² у малыша и близнеца и cos(W_малыш − W_0, W_близнец − W_0) — на блоке рождения (р1 № 13)."""
    n0 = norm(W0) ** 2; rows = []; w0 = cat(W0); prev = None
    for i, s in enumerate(S):
        pk, pt = common(s["kid"]["p"], IN0, H0), common(s["twin"]["p"], IN0, H0)
        assert all(pk[k].shape == W0[k].shape for k in KEYS), "блок рождения не совпал с первым снимком"
        row = {"i": i, "kid": float((cat(pk) * w0).sum() / n0), "twin": float((cat(pt) * w0).sum() / n0),
               "cos_kid_twin_from_W0": cos(cat(sub(pk, W0)), cat(sub(pt, W0))), "cos_W0": {"kid": cos(cat(pk), w0), "twin": cos(cat(pt), w0)}}
        if prev is not None:  # р2 № 2: радиальный рост шага ρ = ⟨W_t − W_{t−1}, W_{t−1}⟩/‖W_{t−1}‖² на блоке рождения и прирост доли сверх него
            row["rho_step"], row["excess"] = {}, {}
            for w, cur in (("kid", pk), ("twin", pt)):
                a, b = cat(prev[0][w]), cat(cur); rho = float(((b - a) * a).sum() / (a * a).sum())
                row["rho_step"][w] = rho; row["excess"][w] = row[w] - (1 + rho) * prev[1][w]
        rows.append(row); prev = ({"kid": pk, "twin": pt}, row)
    return rows


def acc_sets_task(K, cur, seed, n=N_T):
    """Наборы М3ф по задачам (р1 № 5): задача текущего предмета — n примеров на длинах 4–7 (n/4 на длину), прежние 24 — n на 10 цифрах."""
    r = np.random.default_rng(seed); out = {}
    for f in cur: out[f"cur{f}"] = [K.batch(r, [f] * (n // 4), nd=d) for d in range(4, 8)]
    for f in range(24): out[f"old{f}"] = [K.batch(r, [f] * n, nd=10)]
    return out


def trunc_full(D, R):
    """Усечение до ранга R; R ≥ полного ранга — сам Δ без SVD (точно)."""
    if R >= min(D.shape): return D.copy()
    return trunc(D, R)


def m3f_task(pa_c, pb, Ssel, Scon, order, rng):
    """М3ф по задачам (р1 № 5): критерий — max по задачам |acc(B(R)) − acc(B)| ≤ TOL_T; ранг — наименьший R сетки, начиная с которого держат
    все большие R; ранг выбирается на наборе Ssel и проверяется на независимом Scon. Сетка — RANKS_T ниже H_A и полный ранг H_A."""
    H = pa_c["Uz"].shape[0]; D = {g: np.asarray(pb["U" + g][:H, :H], np.float64) - pa_c["U" + g] for g in GATES}
    grid = sorted({R for R in RANKS_T if R < H} | {H})
    def one(S):
        base = accs(pb, S, order); keys = [k for k in base if base[k] is not None]; rows = []
        for R in grid:
            a = accs(with_U(pb, pa_c, {g: pa_c["U" + g] + trunc_full(D[g], R) for g in GATES}), S, order)
            w = max(keys, key=lambda k: abs(a[k] - base[k])); dev = abs(a[w] - base[w])
            rows.append({"R": int(R), "max_dev": float(dev), "worst": w, "holds": bool(dev <= TOL_T + 1e-12)})
        rank = next((rows[j]["R"] for j in range(len(rows)) if all(x["holds"] for x in rows[j:])), None)
        return base, rows, rank
    bs, rs, rk = one(Ssel); bc, rc, rkc = one(Scon)
    sh = accs(with_U(pb, pa_c, {g: pa_c["U" + g] + rng.permutation(D[g].ravel()).reshape(D[g].shape) for g in GATES}), Scon, order)
    resid = []
    for R in [x for x in grid if x < H][-2:]:  # р2 № 3: та же норма остатка ΔU − ΔU_R, случайное направление
        T = {g: trunc_full(D[g], R) for g in GATES}; nr = {g: float(np.linalg.norm(D[g] - T[g])) for g in GATES}; devs = []
        for _ in range(RESID_REPS):
            E = {g: rng.normal(size=D[g].shape) for g in GATES}; E = {g: E[g] * (nr[g] / np.linalg.norm(E[g])) for g in GATES}
            a = accs(with_U(pb, pa_c, {g: pa_c["U" + g] + T[g] + E[g] for g in GATES}), Scon, order)
            devs.append(float(max(abs(a[k] - bc[k]) for k in bc if bc[k] is not None)))
        resid.append({"R": int(R), "resid_norm": nr, "max_dev": devs, "holds": [bool(d <= TOL_T + 1e-12) for d in devs]})
    return {"grid": [int(x) for x in grid], "tol": TOL_T, "n_per_task": N_T,
            "select": {"rows": rs, "func_rank": rk}, "confirm": {"rows": rc, "func_rank": rkc,
            "holds_at_select_rank": next((x["holds"] for x in rc if x["R"] == rk), None)},
            "shuffled_full_max_dev": float(max(abs(sh[k] - bc[k]) for k in bc if bc[k] is not None)), "resid_null": resid}


def boot_cka(hA, hB, probes, rng, B=BOOT_B):
    """Бутстреп линейной CKA по пачкам проб (пачка — единица: строки пачки — все шаги её последовательностей). Суммы по пачкам считаются
    один раз: Aᶜᵀ Aᶜ = Σ w_b A_bᵀ A_b − n μ μᵀ. Точка — веса 1 (= cka). Веса пачек берутся из rng; одно зерно у малыша и близнеца — парная разность."""
    rows = [X.shape[0] * X.shape[1] for X in probes]; off = np.cumsum([0] + rows); assert off[-1] == len(hA) == len(hB), (off[-1], len(hA), len(hB))
    G = [(hA[a:b].T @ hA[a:b], hB[a:b].T @ hA[a:b], hB[a:b].T @ hB[a:b], hA[a:b].sum(0), hB[a:b].sum(0), b - a) for a, b in zip(off[:-1], off[1:])]
    def ck(w):
        AA, BA, BB = (sum(x * g[j] for x, g in zip(w, G) if x) for j in range(3)); sa, sb = (sum(x * g[j] for x, g in zip(w, G) if x) for j in (3, 4))
        n = float(sum(x * g[5] for x, g in zip(w, G))); ma, mb = sa / n, sb / n
        AA = AA - n * np.outer(ma, ma); BA = BA - n * np.outer(mb, ma); BB = BB - n * np.outer(mb, mb)
        den = np.linalg.norm(AA) * np.linalg.norm(BB); return float(np.linalg.norm(BA) ** 2 / den) if den > 0 else None
    nb = len(G); reps = [ck(np.bincount(rng.integers(0, nb, nb), minlength=nb)) for _ in range(B)]
    return {"point": ck(np.ones(nb)), "B": int(B), "units": int(nb), "reps": reps}


def untrained_in(K, IN, H, seed):
    """Необученная сеть той же формы с масштабом входа IN (р1 № 14а): kid2.IN и H ставятся на время постройки."""
    import kid2
    old = (kid2.IN, kid2.H); kid2.IN = int(IN); K._setH(H)
    try: n = K._net()(np.random.default_rng(seed)); p = {k: n.p[k] for k in KEYS}
    finally: kid2.IN = old[0]; K._setH(old[1])
    assert dims(p) == (IN, H), (dims(p), IN, H)
    return p


def truth_ladder(p, probes, probes2, order, IN, seed, sig=LADDER_SIG):
    """Лестница возмущений с правдой от кода (р1 № 14в): копия = wsym.transform(p, π, знаки) + гауссов шум σ·(ст. откл. каждой матрицы).
    Правда: нейрон j сети p — нейрон π⁻¹[j] копии. Сопоставление и CKA — на probes, ответы — на отдельных probes2. Меры М9/М10 должны
    идти монотонно по σ; при σ = 0 — восстановление 1 (кроме постоянных нейронов) и расстояние М10 ≈ 0."""
    r = rg(seed, 77); H = dims(p)[1]; perm = r.permutation(H); sign = np.where(r.random(H) < .5, -1, 1); inv = np.argsort(perm)
    p64 = {k: np.asarray(v, np.float64) for k, v in p.items()}; q0 = wsym.transform(p64, perm, sign)
    hK, _ = acts(p, probes, order); _, aK2 = acts(p, probes2, order); live = hK.std(0) >= CONST; rows = []
    for s in sig:
        q = {k: (v + s * v.std() * r.normal(size=v.shape)).astype(p[k].dtype) for k, v in q0.items()}
        hT, _ = acts(q, probes, order); _, aT2 = acts(q, probes2, order); C = corr(hK, hT); m = hungarian(C)
        mr = np.abs(C[np.arange(H), m])  # р2 № 5: сила сопоставления — та же мера, что matched_abs_rho у М9
        rows.append({"sigma": float(s), "recovered": float((m == inv).mean()), "recovered_live": float((m == inv)[live].mean()) if live.any() else None,
                     "matched_abs_rho_mean": float(mr.mean()), "matched_abs_rho_live_mean": float(mr[live].mean()) if live.any() else None,
                     "answers_agree": float((aK2 == aT2).mean()), "cka": cka(hK, hT),
                     "m10_aligned": m10(p, q, m, np.where(C[np.arange(H), m] < 0, -1, 1), IN)["aligned_fixed"]})
    return rows


# ---------- цепочка ----------

def untrained(K, IN, H, seed):
    """Необученная сеть той же формы (инициализация kid/gru.py, своё зерно)."""
    K._setH(H); n = K._net()(np.random.default_rng(seed)); p = {k: n.p[k] for k in KEYS}
    p = {k: (v[:IN] if k[0] == "W" and k != "Wo" else v) for k, v in p.items()}
    assert dims(p) == (IN, H), (dims(p), IN, H)
    return p


def open_codes(meta, F):
    return list(range(min(int(meta["stage"]), F - 1) + 1))


def cur_codes(meta, F):
    """Текущий предмет снимка B: коды предмета meta.subj (kid/subjects.py), иначе матрицы 24–28 (kid6), иначе все."""
    import subjects
    s = int(meta.get("subj", 0) or 0)
    if s: lo = subjects.first_code(s); return list(range(lo, min(F, lo + len(subjects.SUBJECTS[s - 1][1]))))
    return list(range(24, F)) if F > 24 else list(range(F))


def run(paths, K, n_probes=2000, seed=16122028, who=("kid", "twin"), do3f=True):
    S = [snap(p) for p in paths]; order = K.ORDER  # потоки случайных чисел — свои на пару и меру (rg; р1 № 11)
    chainH = sorted({dims(s["kid"]["p"])[1] for s in S}.union(*[meta_bounds(s["meta"]) for s in S]))
    out = {"seed": seed, "n_probes": n_probes, "order": order, "chain": [], "norms": [], "pairs": [], "triples": [], "same_day": []}
    for s in S:
        IN, H = dims(s["kid"]["p"]); m = s["meta"]
        out["chain"].append({"path": s["path"], "day": m.get("day"), "stage": m.get("stage"), "subj": m.get("subj", 0), "IN": IN, "H": H,
                             "kid_t": s["kid"]["t"], "twin_t": s["twin"]["t"], "has_F": "F" in s["kid"], "has_ema": "ema" in s["kid"]})
        out["norms"].append({w: m7(s[w]["p"], hblocks(chainH, H)) for w in who})
    for i in range(len(S) - 1):
        A, B = S[i], S[i + 1]; IN, H = dims(A["kid"]["p"]); bl = hblocks(chainH, H)
        Fb = dims(B["kid"]["p"])[0] - 20; Fa = IN - 20
        probes = make_probes(K, open_codes(A["meta"], Fa), n_probes, seed + 1000 + i)
        Sacc = acc_sets(K, cur_codes(B["meta"], Fb), seed + 2000 + i) if do3f else None
        Ssel = acc_sets_task(K, cur_codes(B["meta"], Fb), seed + 8000 + i) if do3f else None
        Scon = acc_sets_task(K, cur_codes(B["meta"], Fb), seed + 9000 + i) if do3f else None
        fb = fisher_batches(K, np.random.default_rng(seed + 3000 + i), open_codes(A["meta"], Fa))  # одни пробы Фишера у малыша и близнеца
        INb, Hb = dims(B["kid"]["p"])
        row = {"a": i, "b": i + 1, "day_a": A["meta"].get("day"), "day_b": B["meta"].get("day"),  # тип дня из meta (р1 № 7, 12)
               "grows_in_pair": bool(Hb > H or INb > IN), "subj_a": A["meta"].get("subj", 0), "subj_b": B["meta"].get("subj", 0)}
        boots = {}
        for w in who:
            wi = ("kid", "twin").index(w)  # номер потока не зависит от состава who
            pa, pb = common(A[w]["p"], IN, H), common(B[w]["p"], IN, H); D = sub(pb, pa)
            r = {"m1": m1(pa, pb, IN, bl), "m2": gauge_share(D, IN), "m3": m3(pa, pb, rg(seed, 3, i, wi)),
                 "m4": m4(A[w]["m"], A[w]["v"], A[w]["t"], IN, H, D, rg(seed, 4, i, wi))}
            r["nulls"] = nulls_pair(pa, pb, common(A[w]["ema"], IN, H) if "ema" in A[w] else None, IN, H, B[w]["t"] - A[w]["t"],
                                    LR_EFF[w], seed, i, wi)
            r["m6"] = {"probe_F": m6(common(probe_fisher(A[w]["p"], K, fb), IN, H), D)}
            if "F" in A[w]: r["m6"]["ewc_F"] = m6(common(A[w]["F"], IN, H), D)
            hA, _ = acts(A[w]["p"], probes, order); hB, _ = acts(B[w]["p"], probes, order)
            hU, _ = acts(untrained_in(K, *dims(B[w]["p"]), seed + 4000 + i), probes, order)
            r["m8"] = m8(hA, hB, hU)
            bt = boot_cka(hA, hB[:, :hA.shape[1]], probes, rg(seed, 8, i))  # одно зерно на пару — парная разность малыш − близнец (р2 № 6)
            r["m8"]["boot_cka_common"] = {k: bt[k] for k in ("point", "B", "units")} | {"sd": float(np.std(bt["reps"], ddof=1))}; boots[w] = bt["reps"]
            if do3f:
                r["m3f"] = m3f(common(A[w]["p"], IN, H), B[w]["p"], Sacc, order, rg(seed, 31, i, wi))
                r["m3f_task"] = m3f_task(common(A[w]["p"], IN, H), B[w]["p"], Ssel, Scon, order, rg(seed, 32, i, wi))
            row[w] = r
        if set(boots) >= {"kid", "twin"}:
            dd = np.subtract(boots["kid"], boots["twin"]); pt_ = row["kid"]["m8"]["boot_cka_common"]["point"] - row["twin"]["m8"]["boot_cka_common"]["point"]
            row["m8_kid_minus_twin"] = {"point": float(pt_), "sd": float(np.std(dd, ddof=1)), "q025": float(np.quantile(dd, .025)), "q975": float(np.quantile(dd, .975))}
        out["pairs"].append(row)
    for i in range(len(S) - 2):
        A, B, C = S[i], S[i + 1], S[i + 2]; IN, H = dims(A["kid"]["p"])
        tr = {"a": i}
        for w in who:
            wi = ("kid", "twin").index(w)
            pa, pb, pc = common(A[w]["p"], IN, H), common(B[w]["p"], IN, H), common(C[w]["p"], IN, H)
            tr[w] = {**m5(pa, pb, pc, IN), "radial": m5_radial(pa, pb, pc, rg(seed, 5, i, wi))}
        out["triples"].append(tr)
    IN0, H0 = dims(S[0]["kid"]["p"])
    out["gamma"] = {w: gamma_fit(S, w, IN0, H0) for w in who}
    if set(who) >= {"kid", "twin"}:
        for i, s in enumerate(S):
            IN, H = dims(s["kid"]["p"]); assert dims(s["twin"]["p"]) == (IN, H)
            probes = make_probes(K, open_codes(s["meta"], IN - 20), n_probes, seed + 5000 + i)
            hK, aK = acts(s["kid"]["p"], probes, order); hT, aT = acts(s["twin"]["p"], probes, order)
            hU, _ = acts(untrained_in(K, IN, H, seed + 6000 + i), probes, order)
            r9, perm, sign = m9(hK, hT, hU, aK, aT, hblocks(chainH, H), rg(seed, 9, i))
            probes2 = make_probes(K, open_codes(s["meta"], IN - 20), n_probes, seed + 7000 + i)  # ответы — на отдельных пробах (р1 № 14в)
            _, aK2 = acts(s["kid"]["p"], probes2, order); _, aT2 = acts(s["twin"]["p"], probes2, order)
            r9["answers_agree_sep"] = float((aK2 == aT2).mean())
            out["same_day"].append({"i": i, "m9": r9, "m10": m10(s["kid"]["p"], s["twin"]["p"], perm, sign, IN)})
            if i == len(S) - 1: out["truth_ladder"] = {"i": i, "rows": truth_ladder(s["kid"]["p"], probes, probes2, order, IN, seed)}
        out["start"] = {"IN0": IN0, "H0": H0, "rows": start_share(S, birth(K, IN0, H0), IN0, H0)}
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("paths", nargs="+"); ap.add_argument("--json", required=True)
    ap.add_argument("--probes", type=int, default=2000); ap.add_argument("--seed", type=int, default=16122028)
    ap.add_argument("--no3f", action="store_true")
    a = ap.parse_args()
    import noah  # noqa: F401 — расширяет kid2.FAM задачами школы по NOAH_SUBJ
    import kid2 as K
    assert K.CELL == "gru", "дневник весов — для GRU (KID_CELL=gru)"
    o = run(a.paths, K, a.probes, a.seed, do3f=not a.no3f)
    json.dump(o, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"снимков {len(o['chain'])}, пар {len(o['pairs'])}, троек {len(o['triples'])}; вывод — {a.json}")


if __name__ == "__main__":
    main()
