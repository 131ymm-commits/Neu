#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«Квант изменения», вторая расчётная проверка: движение вдоль орбиты масштаба.

Документ: docs/2026-12-03_quantum_of_change.md, §4.2, пп. 2–4. Проверяются выводы, дописанные после
независимой проверки и арбитра (docs/2026-12-03_quantum_of_change_review.md):
  A. градиент любого батча ортогонален орбите масштаба (тождество Эйлера), и ручной градиент верен;
  B. шаг простого градиентного спуска меняет Q ровно на eta^2 (|g_in|^2 - |g_out|^2);
  C. шаг с покоординатным масштабом (знак градиента, как первый шаг Adam; деление на корень из
     среднего квадрата) орбите не ортогонален;
  D. затухание весов: Q' = (1 - eta*kappa)^2 Q;
  E. оценка градиента эволюционной стратегией (антитетическая) имеет составляющую вдоль орбиты:
     среднее около нуля, разброс |grad R| / sqrt(число пар);
  F. снос от сглаживания: dJ/dln(lambda) против первой поправки -sigma^2 (G2 - G1) sinh(2h)/h;
  G. изотропный шум: E[dQ] = s^2 (n_in - n_out);
  H. мутации с делением на чувствительность выхода (SM-G, Lehman и др. 2017) ковариантны к масштабу
     точно; изотропные мутации — нет.
Сеть та же, что в первой проверке (тот же поток случайных чисел): 8–16–16–1, ReLU.
Q = |W1|^2 + |b1|^2 - |W2|^2; масштаб: (W1, b1) * lambda, W2 / lambda.
Это расчёт формул на игрушечной сети, не опыт: вердикта и предрегистрации нет.

Запуск: python3 docs/2026-12-03_quantum_of_change_checks2.py <out.json> [--stub]
Код выхода 1, если не прошла хоть одна внутренняя проверка.
"""
import json
import math
import os
import sys

import numpy as np

SEED = 20261203
STUB = "--stub" in sys.argv
OUT = [a for a in sys.argv[1:] if not a.startswith("--")][0]
ARCHIVE = "gha_out/quant_checks/checks.json"  # первая проверка: сверка G1, G2, G0
checks = {}


def chk(name, ok):
    checks[name] = bool(ok)


def relu(z):
    return np.maximum(z, 0.0)


def init(rng, d=8, h=16):
    return [rng.normal(0, 1 / math.sqrt(d), (h, d)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (h, h)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (1, h)), rng.normal(0, 0.3, 1)]


def fwd(p, X):
    W1, b1, W2, b2, W3, b3 = p
    return relu(relu(X @ W1.T + b1) @ W2.T + b2) @ W3.T + b3


def scaled(p, lm):
    W1, b1, W2, b2, W3, b3 = p
    return [W1 * lm, b1 * lm, W2 / lm, b2, W3, b3]


def dot(a, b):
    return float(sum(np.sum(x * y) for x, y in zip(a, b)))


def norm(a):
    return math.sqrt(dot(a, a))


def gen(p):
    """Касательный вектор орбиты масштаба в точке p: d/dln(lambda)."""
    W1, b1, W2, b2, W3, b3 = p
    return [W1, b1, -W2, np.zeros_like(b2), np.zeros_like(W3), np.zeros_like(b3)]


def qval(p):
    return float(np.sum(p[0] ** 2) + np.sum(p[1] ** 2) - np.sum(p[2] ** 2))


def loss_grad(p, Xb, yb):
    """L = среднее (f - y)^2 по батчу; ручное обратное распространение."""
    W1, b1, W2, b2, W3, b3 = p
    Z1 = Xb @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    A2 = relu(Z2)
    f = A2 @ W3.T + b3
    n = Xb.shape[0]
    d3 = 2.0 * (f - yb) / n
    d2 = (d3 @ W3) * (Z2 > 0)
    d1 = (d2 @ W2) * (Z1 > 0)
    g = [d1.T @ Xb, d1.sum(0), d2.T @ A1, d2.sum(0), d3.T @ A2, d3.sum(0)]
    return g, float(np.mean((f - yb) ** 2))


def out_grads(p, Xs):
    """Градиенты выхода по параметрам на каждом входе (для чувствительности и G)."""
    W1, b1, W2, b2, W3, b3 = p
    Z1 = Xs @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    A2 = relu(Z2)
    D2 = (Z2 > 0) * W3
    D1 = (D2 @ W2) * (Z1 > 0)
    return Z1, A1, Z2, A2, D1, D2


def sensitivity(p, Xs):
    """Lehman и др. 2017: s = sqrt(sum_k (sum_i |d NN(X_i)_k / d w| / I)^2); выход один, поэтому s = среднее |d f / d w|."""
    Z1, A1, Z2, A2, D1, D2 = out_grads(p, Xs)
    n = Xs.shape[0]
    return [np.abs(D1).T @ np.abs(Xs) / n, np.abs(D1).mean(0), np.abs(D2).T @ np.abs(A1) / n, np.abs(D2).mean(0),
            np.abs(A2).mean(0, keepdims=True), np.ones(1)]


def main():
    d, h = 8, 16
    rng = np.random.default_rng(SEED + 1)  # тот же поток, что в первой проверке: сначала входы, потом сеть
    X = rng.normal(0, 1, (200 if STUB else 2000, d))
    p0 = init(rng, d, h)
    Xs = X[: (64 if STUB else 256)]
    y_all = fwd(init(np.random.default_rng(SEED + 21), d, h), X)  # цель — другая случайная сеть
    ys = y_all[: Xs.shape[0]]
    shapes = [q.shape for q in p0]
    n_in = int(p0[0].size + p0[1].size)
    n_out = int(p0[2].size)
    n_all = int(sum(q.size for q in p0))
    xg = gen(p0)
    xg_n = norm(xg)
    xhat = [q / xg_n for q in xg]
    res = {"script": "docs/2026-12-03_quantum_of_change_checks2.py", "seed": SEED, "stub": STUB,
           "numpy": np.__version__, "python": sys.version.split()[0],
           "net": {"inputs": d, "hidden": [h, h], "outputs": 1, "params": n_all, "n_in": n_in, "n_out": n_out,
                   "points": int(X.shape[0]), "points_small": int(Xs.shape[0]), "Q": qval(p0),
                   "orbit_tangent_norm": xg_n}}

    # --- сверка с первой проверкой: G1, G2, G0 на тех же входах
    Z1, A1, Z2, A2, D1, D2 = out_grads(p0, Xs)
    G1 = float(np.mean(np.sum(D1 ** 2, 1) * (np.sum(Xs ** 2, 1) + 1.0)))
    G2 = float(np.mean(np.sum(D2 ** 2, 1) * np.sum(A1 ** 2, 1)))
    G0 = float(np.mean(np.sum(D2 ** 2, 1) + np.sum(A2 ** 2, 1) + 1.0))
    res["G"] = {"G1_in": G1, "G2_out": G2, "G0_rest": G0, "sum_mean_sq_output_gradient": G1 + G2 + G0,
                "sum_over_params": (G1 + G2 + G0) / n_all}
    if not STUB and os.path.exists(ARCHIVE):
        arc = json.load(open(ARCHIVE, encoding="utf-8"))["E_symmetry"]["relu_scale_orbit"]
        dev = max(abs(G1 - arc["G1_in"]), abs(G2 - arc["G2_out"]), abs(G0 - arc["G0_rest"]))
        res["G"]["max_abs_diff_from_first_check"] = dev
        chk("0: G1, G2, G0 совпали с первой проверкой (сверка с архивом)", dev < 1e-9)
    else:
        res["G"]["max_abs_diff_from_first_check"] = None

    # --- A. ручной градиент верен; градиент любого батча ортогонален орбите
    g_full, l_full = loss_grad(p0, X, y_all)
    # Первый прогон на раннере (gha_out/quant_checks2/, запуск 47180738812, код 1) не прошёл сверку с конечными
    # разностями: 12 случайных координат, порог 1e-5 по относительной ошибке, вышло 2,2e-4 (на заглушке 3,6e-8).
    # Предположение: шаг разности пересёк излом ReLU на одном из 2000 входов (на заглушке входов 200).
    # Проверка предположения: координаты делятся на «чистые» (набор активных нейронов при p+e, p и p-e один и тот же
    # на всех входах) и «с изломом». На чистых потери квадратичны по одной координате, и центральная разность точна
    # до округления. Порог для чистых — абсолютный плюс относительный: |разность - градиент| <= 1e-7 + 1e-6 |градиент|
    # (чисто относительный порог ломается на координатах с малым градиентом: округление разности около 1e-9).
    def pattern(p):
        W1, b1, W2, b2, W3, b3 = p
        Z1 = X @ W1.T + b1
        Z2 = relu(Z1) @ W2.T + b2
        return np.concatenate([(Z1 > 0).ravel(), (Z2 > 0).ravel()])

    pat0 = pattern(p0)

    def fd_at(k, idx, e=1e-6):
        pp = [q.copy() for q in p0]
        pm = [q.copy() for q in p0]
        pp[k][idx] += e
        pm[k][idx] -= e
        num = (loss_grad(pp, X, y_all)[1] - loss_grad(pm, X, y_all)[1]) / (2 * e)
        ana = float(g_full[k][idx])
        flips = int(np.sum(pattern(pp) != pat0) + np.sum(pattern(pm) != pat0))
        return {"layer": k, "index": [int(i) for i in idx], "step": e, "analytic": ana, "numeric": num,
                "abs_error": abs(num - ana), "rel_error": abs(num - ana) / max(1e-12, abs(num), abs(ana)),
                "pattern_flips": flips}

    def fd_ok(r):
        return r["abs_error"] <= 1e-7 + 1e-6 * abs(r["analytic"])

    rngA = np.random.default_rng(SEED + 22)
    fd_first = []
    for _ in range(12):  # те же 12 координат, что в первом прогоне: порядок обращений к rngA не менялся
        k = int(rngA.integers(0, 6))
        idx = tuple(int(rngA.integers(0, s)) for s in shapes[k])
        fd_first.append(fd_at(k, idx))
    fd_err = max(r["rel_error"] for r in fd_first)
    worst = max(fd_first, key=lambda r: r["rel_error"])
    rngFD = np.random.default_rng(SEED + 27)  # свой поток: остальные разделы от него не зависят
    fd_new = []
    for _ in range(30 if STUB else 120):
        k = int(rngFD.integers(0, 6))
        idx = tuple(int(rngFD.integers(0, s)) for s in shapes[k])
        fd_new.append(fd_at(k, idx))
    fd_all = fd_first + fd_new
    fd_clean = [r for r in fd_all if r["pattern_flips"] == 0]
    fd_kink = [r for r in fd_all if r["pattern_flips"] > 0]
    # положительный контроль детектора изломов: сдвиг порога нейрона на удвоенное наименьшее |Z1| излом пересекает
    Z1_0 = X @ p0[0].T + p0[1]
    i_k, j_k = np.unravel_index(int(np.argmin(np.abs(Z1_0))), Z1_0.shape)
    ctrl = fd_at(1, (int(j_k),), e=2.0 * float(abs(Z1_0[i_k, j_k])))
    fd2 = {"step": 1e-6, "tolerance": "abs_error <= 1e-7 + 1e-6*|analytic|",
           "first_run_value_of_max_rel_error": 0.00021915,
           "first12": fd_first, "first12_worst": worst,
           "first12_not_ok": sum(1 for r in fd_first if not fd_ok(r)),
           "first12_not_ok_without_flips": sum(1 for r in fd_first if not fd_ok(r) and r["pattern_flips"] == 0),
           "coords": len(fd_all), "clean_coords": len(fd_clean), "kink_coords": len(fd_kink),
           "clean_by_param_group": [sum(1 for r in fd_clean if r["layer"] == k) for k in range(6)],
           "clean_max_abs_error": max(r["abs_error"] for r in fd_clean) if fd_clean else None,
           "clean_max_rel_error": max(r["rel_error"] for r in fd_clean) if fd_clean else None,
           "clean_min_abs_analytic_nonzero": min([abs(r["analytic"]) for r in fd_clean if r["analytic"] != 0.0],
                                                 default=None),
           "clean_zero_analytic": sum(1 for r in fd_clean if r["analytic"] == 0.0),
           "clean_not_ok": sum(1 for r in fd_clean if not fd_ok(r)),
           "kink_not_ok": sum(1 for r in fd_kink if not fd_ok(r)),
           "kink_max_abs_error": max(r["abs_error"] for r in fd_kink) if fd_kink else None,
           "kink_max_rel_error": max(r["rel_error"] for r in fd_kink) if fd_kink else None,
           "kink_list": fd_kink, "kink_detector_control": ctrl}
    nb = 20 if STUB else 200
    cos_layer, cos_neuron, batch_proj = [], [], []
    grads_mb = []
    for _ in range(nb):
        ii = rngA.choice(X.shape[0], 32, replace=False)
        g, _ = loss_grad(p0, X[ii], y_all[ii])
        grads_mb.append(g)
        gn = norm(g)
        cos_layer.append(abs(dot(g, xg)) / (gn * xg_n))
        batch_proj.append(dot(g, xhat))
        for j in range(h):
            c = float(np.sum(g[0][j] * p0[0][j]) + g[1][j] * p0[1][j] - np.sum(g[2][:, j] * p0[2][:, j]))
            nj = math.sqrt(float(np.sum(p0[0][j] ** 2) + p0[1][j] ** 2 + np.sum(p0[2][:, j] ** 2)))
            cos_neuron.append(abs(c) / (gn * nj))
    res["A_batch_gradient"] = {"finite_difference_max_rel_error": fd_err, "finite_difference_by_kinks": fd2,
                               "batches": nb, "batch_size": 32,
                               "max_abs_cos_with_layer_orbit": max(cos_layer),
                               "max_abs_cos_with_neuron_orbits": max(cos_neuron),
                               "std_projection_on_unit_tangent": float(np.std(batch_proj)),
                               "full_batch_abs_cos": abs(dot(g_full, xg)) / (norm(g_full) * xg_n),
                               "full_batch_grad_norm": norm(g_full), "full_batch_loss": l_full}
    # прежняя сверка (12 координат без разбора изломов, относительный порог 1e-5) оставлена числом fd_err, без вердикта
    chk("A: на координатах без пересечения изломов ручной градиент сходится с конечными разностями (1e-7 + 1e-6|g|)",
        len(fd_clean) >= 10 and all(fd_ok(r) for r in fd_clean))
    chk("A: чистые координаты есть в каждой из шести групп параметров", min(fd2["clean_by_param_group"]) >= 1)
    chk("A: в прежних 12 координатах нет промаха без пересечения излома", fd2["first12_not_ok_without_flips"] == 0)
    chk("A: детектор изломов срабатывает на заведомом пересечении", ctrl["pattern_flips"] > 0)
    chk("A: градиент каждого батча ортогонален орбите слоя (|cos| < 1e-10)", max(cos_layer) < 1e-10)
    chk("A: градиент каждого батча ортогонален орбите каждого нейрона (|cos| < 1e-10)", max(cos_neuron) < 1e-10)

    # --- B. шаг простого градиентного спуска: dQ = eta^2 (|g_in|^2 - |g_out|^2)
    rowsB = []
    for eta, g in ((0.05, g_full), (0.05, grads_mb[0]), (0.5, grads_mb[1])):
        p1 = [q - eta * gq for q, gq in zip(p0, g)]
        dq = qval(p1) - qval(p0)
        pred = eta ** 2 * float(np.sum(g[0] ** 2) + np.sum(g[1] ** 2) - np.sum(g[2] ** 2))
        rowsB.append({"eta": eta, "dQ": dq, "prediction": pred, "abs_diff": abs(dq - pred)})
    res["B_gd_step"] = rowsB
    chk("B: шаг спуска меняет Q ровно на eta^2 (|g_in|^2 - |g_out|^2) (1e-10)",
        all(r["abs_diff"] < 1e-10 for r in rowsB))

    # --- C. покоординатный масштаб шага: знак градиента и деление на корень из среднего квадрата
    v = [np.zeros(s) for s in shapes]
    for g in grads_mb[:20]:
        v = [vq + gq ** 2 / 20 for vq, gq in zip(v, g)]
    cos_sign, cos_rms = [], []
    for g in grads_mb:
        sg = [np.sign(gq) for gq in g]
        rm = [gq / (np.sqrt(vq) + 1e-8) for gq, vq in zip(g, v)]
        cos_sign.append(abs(dot(sg, xg)) / (norm(sg) * xg_n))
        cos_rms.append(abs(dot(rm, xg)) / (norm(rm) * xg_n))
    res["C_diagonal_preconditioner"] = {"mean_abs_cos_sign_step": float(np.mean(cos_sign)),
                                        "mean_abs_cos_rms_step": float(np.mean(cos_rms)),
                                        "plain_gradient_max_abs_cos": max(cos_layer)}
    chk("C: шаг по знаку градиента не ортогонален орбите (средний |cos| > 1e-3)", float(np.mean(cos_sign)) > 1e-3)
    chk("C: шаг с делением на корень из среднего квадрата не ортогонален орбите (средний |cos| > 1e-3)",
        float(np.mean(cos_rms)) > 1e-3)

    # --- D. затухание весов
    eta, kappa = 0.05, 0.1
    p1 = [q * (1 - eta * kappa) for q in p0]
    res["D_weight_decay"] = {"eta": eta, "kappa": kappa, "Q_before": qval(p0), "Q_after": qval(p1),
                             "prediction": (1 - eta * kappa) ** 2 * qval(p0)}
    chk("D: затухание весов: Q' = (1 - eta kappa)^2 Q (1e-12)",
        abs(res["D_weight_decay"]["Q_after"] - res["D_weight_decay"]["prediction"]) < 1e-12)

    # --- E. оценка ES: составляющая вдоль орбиты
    def reward(p):
        return -float(np.mean((fwd(p, Xs) - ys) ** 2))

    gR, _ = loss_grad(p0, Xs, ys)  # градиент потерь; у награды тот же модуль
    gR_n = norm(gR)
    sig, pairs = 1e-3, 16
    reps = 50 if STUB else 2000
    rngE = np.random.default_rng(SEED + 23)
    proj = np.zeros(reps)
    for r in range(reps):
        acc = 0.0
        for _ in range(pairs):
            eps = [rngE.normal(0, 1, s) for s in shapes]
            dr = reward([q + sig * e for q, e in zip(p0, eps)]) - reward([q - sig * e for q, e in zip(p0, eps)])
            acc += dr / (2 * sig) * dot(eps, xhat)
        proj[r] = acc / pairs
    pred_std = gR_n / math.sqrt(pairs)
    se_mean = float(np.std(proj) / math.sqrt(reps))
    res["E_es_estimate_along_orbit"] = {"sigma": sig, "pairs": pairs, "repeats": reps, "grad_reward_norm": gR_n,
                                        "abs_cos_grad_reward_with_orbit": abs(dot(gR, xg)) / (gR_n * xg_n),
                                        "mean_projection": float(np.mean(proj)), "se_of_mean": se_mean,
                                        "std_projection": float(np.std(proj)), "prediction_std": pred_std,
                                        "std_over_prediction": float(np.std(proj)) / pred_std,
                                        "batch_gradient_std_projection": float(np.std(batch_proj))}
    chk("E: разброс оценки ES вдоль орбиты равен |grad R| / sqrt(пар) (в пределах 10 %)",
        abs(float(np.std(proj)) / pred_std - 1) < (0.5 if STUB else 0.10))
    chk("E: среднее оценки ES вдоль орбиты при малом sigma не отличимо от нуля (4 ст. ошибки)",
        abs(float(np.mean(proj))) < 4 * se_mean)
    chk("E: у оценки ES разброс вдоль орбиты на много порядков больше, чем у градиента батча",
        float(np.std(proj)) > 1e6 * float(np.std(batch_proj)))

    # --- F. снос от сглаживания: dJ/dln(lambda) при общих случайных числах
    hh = 0.05
    M = 100 if STUB else 4000
    rngF = np.random.default_rng(SEED + 24)
    epsF = [[rngF.normal(0, 1, s) for s in shapes] for _ in range(M)]
    y0 = fwd(p0, Xs)
    rowsF = []
    for sg in (1e-3, 5e-2):
        acc_self, acc_tgt = np.zeros(M), np.zeros(M)
        pp, pm = scaled(p0, math.exp(hh)), scaled(p0, math.exp(-hh))
        for m, e in enumerate(epsF):
            for sgn in (1.0, -1.0):  # антитетическая пара: нечётные по шуму члены сокращаются
                fp = fwd([q + sgn * sg * de for q, de in zip(pp, e)], Xs)
                fm = fwd([q + sgn * sg * de for q, de in zip(pm, e)], Xs)
                acc_self[m] += -0.5 * (np.mean((fp - y0) ** 2) - np.mean((fm - y0) ** 2)) / (2 * hh)
                acc_tgt[m] += -0.5 * (np.mean((fp - ys) ** 2) - np.mean((fm - ys) ** 2)) / (2 * hh)
        pred = -sg ** 2 * (G2 - G1) * math.sinh(2 * hh) / hh
        rowsF.append({"sigma": sg, "h": hh, "draws": M, "antithetic": True, "prediction_first_order": pred,
                      "self_target_dJ_dlnlambda": float(acc_self.mean()),
                      "self_target_se": float(acc_self.std() / math.sqrt(M)),
                      "self_target_over_prediction": float(acc_self.mean()) / pred,
                      "other_target_dJ_dlnlambda": float(acc_tgt.mean()),
                      "other_target_se": float(acc_tgt.std() / math.sqrt(M)),
                      "other_target_over_prediction": float(acc_tgt.mean()) / pred})
    res["F_smoothing_drift"] = {"rows": rowsF, "sign_note": "отрицательное значение: сглаженная награда растёт при уменьшении lambda"}
    chk("F: при малом sigma снос для цели, равной выходу сети, сходится с первой поправкой (в пределах 15 %)",
        abs(rowsF[0]["self_target_over_prediction"] - 1) < (0.9 if STUB else 0.15))
    chk("F: знак сноса совпадает с первой поправкой при обоих sigma (цель — выход сети)",
        all(r["self_target_dJ_dlnlambda"] * r["prediction_first_order"] > 0 for r in rowsF))

    # --- G. изотропный шум: E[dQ] = s^2 (n_in - n_out)
    s_n = 0.3
    Mg = 500 if STUB else 20000
    rngG = np.random.default_rng(SEED + 25)
    win = np.concatenate([p0[0].ravel(), p0[1].ravel()])
    wout = p0[2].ravel()
    xi_in = rngG.normal(0, s_n, (Mg, n_in))
    xi_out = rngG.normal(0, s_n, (Mg, n_out))
    dq = 2 * (xi_in @ win - xi_out @ wout) + np.sum(xi_in ** 2, 1) - np.sum(xi_out ** 2, 1)
    predG = s_n ** 2 * (n_in - n_out)
    seG = float(dq.std() / math.sqrt(Mg))
    res["G_isotropic_noise"] = {"s": s_n, "draws": Mg, "mean_dQ": float(dq.mean()), "se": seG, "prediction": predG,
                                "std_dQ": float(dq.std()), "std_linear_term_prediction": 2 * s_n * xg_n}
    chk("G: изотропный шум: среднее dQ = s^2 (n_in - n_out) (4 ст. ошибки)", abs(float(dq.mean()) - predG) < 4 * seG)

    # --- H. мутации с делением на чувствительность: ковариантность к масштабу
    s0 = sensitivity(p0, Xs)
    floor = 0.02  # отсечка малых чувствительностей; задана в базовой точке, поэтому одна и та же на всей орбите
    mask = [(sq > floor).astype(float) for sq in s0]
    rngH = np.random.default_rng(SEED + 26)
    tau = 0.01
    nm = 10 if STUB else 50
    rowsH = []
    for lm in (1.0 / 3.0, 3.0, 16.0):
        pl = scaled(p0, lm)
        sl = sensitivity(pl, Xs)
        want = [s0[0] / lm, s0[1] / lm, s0[2] * lm, s0[3], s0[4], s0[5]]
        rel = max(float(np.max(np.abs(a - b) / np.maximum(np.abs(b), 1e-300) * (b > 1e-12))) for a, b in zip(sl, want))
        md_sm, md_iso, ms_sm = 0.0, 0.0, 0.0
        for _ in range(nm):
            dl = [rngH.normal(0, tau, s) for s in shapes]
            m0 = [mq * dq_ / np.maximum(sq, 1e-300) for mq, dq_, sq in zip(mask, dl, s0)]
            ml = [mq * dq_ / np.maximum(sq, 1e-300) for mq, dq_, sq in zip(mask, dl, sl)]
            ya = fwd([q + mm for q, mm in zip(pl, ml)], Xs)
            yb = fwd([q + mm for q, mm in zip(p0, m0)], Xs)
            md_sm = max(md_sm, float(np.max(np.abs(ya - yb))))
            ms_sm = max(ms_sm, float(np.mean((yb - y0) ** 2)))
            yi_a = fwd([q + dd for q, dd in zip(pl, dl)], Xs)
            yi_b = fwd([q + dd for q, dd in zip(p0, dl)], Xs)
            md_iso = max(md_iso, float(np.max(np.abs(yi_a - yi_b))))
        rowsH.append({"lambda": lm, "sensitivity_scaling_max_rel_error": rel,
                      "max_abs_output_diff_sensitivity_mutation": md_sm,
                      "max_abs_output_diff_isotropic_mutation": md_iso,
                      "max_mean_sq_output_change_of_mutation": ms_sm})
    res["H_safe_mutations"] = {"tau": tau, "mutations": nm, "floor": floor,
                               "coords_not_mutated": int(sum(int(np.sum(sq <= floor)) for sq in s0)),
                               "coords_zero_sensitivity": int(sum(int(np.sum(sq <= 1e-12)) for sq in s0)),
                               "share_mutated": float(sum(float(np.sum(mq)) for mq in mask) / n_all),
                               "output_scale": float(np.max(np.abs(y0))), "rows": rowsH}
    chk("H: чувствительность масштабируется как 1/lambda на входящих и lambda на исходящих весах (1e-9)",
        all(r["sensitivity_scaling_max_rel_error"] < 1e-9 for r in rowsH))
    chk("H: мутация с делением на чувствительность даёт тот же выход в любой точке орбиты (1e-9)",
        all(r["max_abs_output_diff_sensitivity_mutation"] < 1e-9 for r in rowsH))
    chk("H: изотропная мутация в разных точках орбиты даёт разный выход (> 1e-3)",
        all(r["max_abs_output_diff_isotropic_mutation"] > 1e-3 for r in rowsH))
    chk("H: мутации не вырождены и умеренны (средний квадрат изменения выхода между 1e-8 и 10)",
        all(1e-8 < r["max_mean_sq_output_change_of_mutation"] < 10 for r in rowsH))

    res["checks"] = checks
    bad = [k for k, v_ in checks.items() if not v_]
    res["checks_failed"] = bad
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("проверок:", len(checks), "| не прошло:", bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
