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
  (у близнеца его нет) и Фишер по пробам из кода у обоих (как kid2.RNN.consolidate: 40 пачек, квадрат градиента kid/gru.py с обрезкой).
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
    return {"frac_abs_gt_0.5": float((big > .5).mean()), "pred": sign_agree(a, D), "shuffled": sign_agree(perm, D)}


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
    f = np.concatenate([np.asarray(F[k], np.float64).ravel() for k in KEYS]); d2 = np.concatenate([D[k].ravel() ** 2 for k in KEYS])
    sf = ((f * d2).sum() / f.sum()) / (d2.sum() / d2.size) if f.sum() > 0 and d2.sum() > 0 else None
    return {"spearman_F_absD": spearman(f, np.sqrt(d2)), "S_F": float(sf) if sf is not None else None}


def fisher_batches(K, rng, codes, nb=40, bs=32):
    """40 пачек по 32 примера задач codes, длины 1–TRAIN_D (kid2.batch) — пробы для Фишера."""
    return [K.batch(rng, list(rng.choice(codes, bs))) for _ in range(nb)]


def probe_fisher(p, K, batches):
    """Фишер по пробам из кода, как kid2.RNN.consolidate: среднее по пачкам квадрата градиента kid/gru.py (обрезка по норме 5),
    веса примеров — единицы. Сеть — GRU с весами p (dtype снимка), ориентация kid2.orient; H модуля ставится по p (ERRORS № 411)."""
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
    sign = np.where(C[idx, m] < 0, -1, 1)
    return res, m, sign


def m10(pk, pt, perm, sign, IN):
    """‖κ(малыш) − κ(π·близнец)‖ / ‖κ(малыш)‖; π, знаки — из М9 (нейрон i выровненного близнеца = его нейрон perm[i] со знаком sign[i])."""
    pk = {k: np.asarray(v, np.float64) for k, v in pk.items()}; pt = {k: np.asarray(v, np.float64) for k, v in pt.items()}
    al = wsym.transform(pt, perm, sign); kk, ka, kt = wsym.gauge_fix(pk, IN), wsym.gauge_fix(al, IN), wsym.gauge_fix(pt, IN)
    return {"aligned_fixed": norm(sub(ka, kk)) / norm(kk), "raw": norm(sub(pt, pk)) / norm(pk), "fixed_noperm": norm(sub(kt, kk)) / norm(kk)}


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
    S = [snap(p) for p in paths]; order = K.ORDER; rng = np.random.default_rng(seed)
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
        fb = fisher_batches(K, np.random.default_rng(seed + 3000 + i), open_codes(A["meta"], Fa))  # одни пробы Фишера у малыша и близнеца
        row = {"a": i, "b": i + 1}
        for w in who:
            pa, pb = common(A[w]["p"], IN, H), common(B[w]["p"], IN, H); D = sub(pb, pa)
            r = {"m1": m1(pa, pb, IN, bl), "m2": gauge_share(D, IN), "m3": m3(pa, pb, rng), "m4": m4(A[w]["m"], A[w]["v"], A[w]["t"], IN, H, D, rng)}
            r["m6"] = {"probe_F": m6(common(probe_fisher(A[w]["p"], K, fb), IN, H), D)}
            if "F" in A[w]: r["m6"]["ewc_F"] = m6(common(A[w]["F"], IN, H), D)
            hA, _ = acts(A[w]["p"], probes, order); hB, _ = acts(B[w]["p"], probes, order)
            hU, _ = acts(untrained(K, *dims(B[w]["p"]), seed + 4000 + i), probes, order)
            r["m8"] = m8(hA, hB, hU)
            if do3f: r["m3f"] = m3f(common(A[w]["p"], IN, H), B[w]["p"], Sacc, order, rng)
            row[w] = r
        out["pairs"].append(row)
    for i in range(len(S) - 2):
        A, B, C = S[i], S[i + 1], S[i + 2]; IN, H = dims(A["kid"]["p"])
        out["triples"].append({"a": i, **{w: m5(common(A[w]["p"], IN, H), common(B[w]["p"], IN, H), common(C[w]["p"], IN, H), IN) for w in who}})
    if set(who) >= {"kid", "twin"}:
        for i, s in enumerate(S):
            IN, H = dims(s["kid"]["p"]); assert dims(s["twin"]["p"]) == (IN, H)
            probes = make_probes(K, open_codes(s["meta"], IN - 20), n_probes, seed + 5000 + i)
            hK, aK = acts(s["kid"]["p"], probes, order); hT, aT = acts(s["twin"]["p"], probes, order)
            hU, _ = acts(untrained(K, IN, H, seed + 6000 + i), probes, order)
            r9, perm, sign = m9(hK, hT, hU, aK, aT, hblocks(chainH, H), rng)
            out["same_day"].append({"i": i, "m9": r9, "m10": m10(s["kid"]["p"], s["twin"]["p"], perm, sign, IN)})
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
