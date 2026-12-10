#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«Квант изменения», третья расчётная проверка (КВ-1, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»).

Документ: docs/2026-12-03_quantum_of_change.md, §4.2 и §7; опись — КВ-1 («то, чего расчёт не проверил»).
Проверяется то, что вторая проверка (docs/2026-12-03_quantum_of_change_checks2.py) оставила без счёта:
  I. шаг с покоординатным масштабом: знак проекции на орбиту (снос или блуждание) в одной точке и на 20 других
     случайных сетях; настоящий Adam — растёт ли типичный сдвиг Q как первая степень шага (у простого спуска —
     как квадрат) и как он растёт с числом шагов;
  J. ES, квадрат шага: E[|g_in|^2 - |g_out|^2] оценки = (1 + 1/N) D + |grad R|^2 (n_in - n_out) / N;
  K. разброс шума оценки ES вдоль орбиты не зависит от sigma (в малом);
  L. инерция: множитель (1 + beta) / (1 - beta) к простому шагу той же эффективной длины — для постоянного
     градиента; для шума батчей множителя нет: сдвиг за шаг eta_eff^2 * ((1 + beta) / (1 - beta) * D_ср + D_шум);
  M. «безопасные мутации» (Lehman и др. 2017): SM-G-SUM ковариантен к масштабу; SM-G-SO — нет; спор о причине
     (третий арбитр: корень; мой вывод: смешение координат недиагональной матрицей) — таблица 3 x 2:
     {полная матрица, блоки по группам симметрии, только диагональ} x {с корнем, без корня};
  N. причина расхождения сноса при цели «другая сеть»: сеть с замороженным рисунком активаций против настоящей;
     порядок малости вклада изломов по sigma.
Сеть та же, что в первых двух проверках (тот же поток случайных чисел): 8–16–16–1, ReLU.
Q = |W1|^2 + |b1|^2 - |W2|^2; масштаб: (W1, b1) * lambda, W2 / lambda.
Это расчёт формул на одной случайной необученной игрушечной сети, не опыт: вердикта и предрегистрации нет.
У каждой внутренней проверки записано, чем она может провалиться (замок ERRORS № 356, п. 19).

Запуск: python3 docs/2026-12-03_quantum_of_change_checks3.py <out.json> [--stub]
Код выхода 1, если не прошла хоть одна внутренняя проверка.
"""
import json
import math
import os
import sys
import time

import numpy as np

SEED = 20261203
STUB = "--stub" in sys.argv
OUT = [a for a in sys.argv[1:] if not a.startswith("--")][0]
ARCHIVE = "gha_out/quant_checks/checks.json"  # первая проверка: сверка G1, G2, G0
checks = {}
fail_modes = {}


def chk(name, ok, can_fail):
    """can_fail — чем проверка может провалиться (что было бы видно, будь вывод неверен)."""
    checks[name] = bool(ok)
    fail_modes[name] = can_fail


def relu(z):
    return np.maximum(z, 0.0)


def init(rng, d=8, h=16):
    return [rng.normal(0, 1 / math.sqrt(d), (h, d)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (h, h)), rng.normal(0, 0.3, h),
            rng.normal(0, 1 / math.sqrt(h), (1, h)), rng.normal(0, 0.3, 1)]


def fwd(p, X):
    W1, b1, W2, b2, W3, b3 = p
    return relu(relu(X @ W1.T + b1) @ W2.T + b2) @ W3.T + b3


def fwd_frozen(p, X, M1, M2):
    """Та же сеть с замороженным рисунком активаций: маски M1, M2 взяты в базовой точке и не меняются."""
    W1, b1, W2, b2, W3, b3 = p
    return (((X @ W1.T + b1) * M1) @ W2.T + b2) * M2 @ W3.T + b3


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
    """L = среднее (f - y)^2 по батчу; ручное обратное распространение (как во второй проверке)."""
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


def flat(p):
    return np.concatenate([np.asarray(q).ravel() for q in p])


def unflat(v, shapes):
    out, i = [], 0
    for s in shapes:
        n = int(np.prod(s))
        out.append(v[i:i + n].reshape(s))
        i += n
    return out


def jacobian(p, Xs):
    """Градиент выхода по всем параметрам на каждом входе: матрица (входы x параметры), порядок как у flat()."""
    W1, b1, W2, b2, W3, b3 = p
    Z1 = Xs @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    A2 = relu(Z2)
    D2 = (Z2 > 0) * W3
    D1 = (D2 @ W2) * (Z1 > 0)
    n = Xs.shape[0]
    return np.concatenate([(D1[:, :, None] * Xs[:, None, :]).reshape(n, -1), D1,
                           (D2[:, :, None] * A1[:, None, :]).reshape(n, -1), D2, A2, np.ones((n, 1))], axis=1)


def main():
    t_start = time.time()
    d, h = 8, 16
    rng = np.random.default_rng(SEED + 1)  # тот же поток, что в первой проверке: сначала входы, потом сеть
    X = rng.normal(0, 1, (200 if STUB else 2000, d))
    p0 = init(rng, d, h)
    Xs = X[: (64 if STUB else 256)]
    y_all = fwd(init(np.random.default_rng(SEED + 21), d, h), X)  # цель — другая случайная сеть
    ys = y_all[: Xs.shape[0]]
    y0 = fwd(p0, Xs)
    shapes = [q.shape for q in p0]
    sizes = [int(q.size) for q in p0]
    n_in = sizes[0] + sizes[1]
    n_out = sizes[2]
    n_all = sum(sizes)
    sl_in = slice(0, n_in)
    sl_out = slice(n_in, n_in + n_out)
    xg = gen(p0)
    xg_n = norm(xg)
    xhat = [q / xg_n for q in xg]
    xhat_f = flat(xhat)
    res = {"script": "docs/2026-12-03_quantum_of_change_checks3.py", "seed": SEED, "stub": STUB,
           "numpy": np.__version__, "python": sys.version.split()[0],
           "net": {"inputs": d, "hidden": [h, h], "outputs": 1, "params": n_all, "n_in": n_in, "n_out": n_out,
                   "points": int(X.shape[0]), "points_small": int(Xs.shape[0]), "Q": qval(p0)}}

    # --- 0. сверка с первой проверкой: G1, G2, G0 на тех же входах; раскладка матрицы градиентов
    J0 = jacobian(p0, Xs)
    G1 = float(np.mean(np.sum(J0[:, sl_in] ** 2, 1)))
    G2 = float(np.mean(np.sum(J0[:, sl_out] ** 2, 1)))
    G0 = float(np.mean(np.sum(J0[:, n_in + n_out:] ** 2, 1)))
    res["G"] = {"G1_in": G1, "G2_out": G2, "G0_rest": G0}
    if not STUB and os.path.exists(ARCHIVE):
        arc = json.load(open(ARCHIVE, encoding="utf-8"))["E_symmetry"]["relu_scale_orbit"]
        dev = max(abs(G1 - arc["G1_in"]), abs(G2 - arc["G2_out"]), abs(G0 - arc["G0_rest"]))
        res["G"]["max_abs_diff_from_first_check"] = dev
        chk("0: G1, G2, G0 из матрицы градиентов совпали с первой проверкой (1e-9)", dev < 1e-9,
            "другая сеть или другие входы, чем в первых двух проверках; ошибка раскладки матрицы градиентов по блокам")
    else:
        res["G"]["max_abs_diff_from_first_check"] = None
    rng0 = np.random.default_rng(SEED + 30)
    dl = rng0.normal(0, 1e-7, n_all)
    lin = J0 @ dl
    fd = (fwd(unflat(flat(p0) + dl, shapes), Xs) - fwd(unflat(flat(p0) - dl, shapes), Xs)).ravel() / 2
    okj = np.abs(lin - fd) <= 1e-12 + 1e-5 * np.abs(lin)
    res["G"]["jacobian_vs_central_difference_share_ok"] = float(np.mean(okj))
    chk("0: матрица градиентов сходится с центральной разностью на 95 % входов и больше", float(np.mean(okj)) >= 0.95,
        "ошибка в порядке столбцов или в обратном проходе: произведение на малый сдвиг не совпало бы с разностью выходов")

    # --- I. покоординатный масштаб шага: знак проекции на орбиту; настоящий Adam против простого спуска
    rngI = np.random.default_rng(SEED + 31)
    nb = 40 if STUB else 400
    batches = [rngI.choice(X.shape[0], 32, replace=False) for _ in range(nb)]
    grads = [flat(loss_grad(p0, X[ii], y_all[ii])[0]) for ii in batches]
    v20 = np.mean(np.stack(grads[:20]) ** 2, axis=0)
    xg_f = flat(xg)
    cs_sign, cs_rms, cs_plain = [], [], []
    for g in grads:
        u1 = -np.sign(g)
        u2 = -g / (np.sqrt(v20) + 1e-8)
        cs_sign.append(float(u1 @ xg_f) / (np.linalg.norm(u1) * xg_n))
        cs_rms.append(float(u2 @ xg_f) / (np.linalg.norm(u2) * xg_n))
        cs_plain.append(float(-g @ xg_f) / (np.linalg.norm(g) * xg_n))

    def summ(a):
        a = np.asarray(a)
        se = float(a.std(ddof=1) / math.sqrt(len(a)))
        return {"mean": float(a.mean()), "se": se, "z": float(a.mean() / se) if se > 0 else None,
                "share_positive": float(np.mean(a > 0)), "mean_abs": float(np.mean(np.abs(a)))}

    res["I_sign_of_projection"] = {"batches": nb, "batch_size": 32, "note": "проекция шага спуска на касательную орбиты в "
                                   "одной точке p0; положительная — Q растёт", "sign_step": summ(cs_sign),
                                   "rms_step": summ(cs_rms), "plain_step_max_abs_cos": float(np.max(np.abs(cs_plain)))}
    chk("I: простой шаг ортогонален орбите на каждом батче (|cos| < 1e-10)", float(np.max(np.abs(cs_plain))) < 1e-10,
        "ошибка в градиенте или в касательном векторе орбиты: тождество Эйлера нарушилось бы")

    # знак проекции на других случайных сетях: есть ли у сноса общий знак или он свой у каждой точки
    n_nets = 5 if STUB else 20
    nb_net = 20 if STUB else 100
    rows_nets = []
    worst_plain = 0.0
    for k in range(n_nets):
        pk = init(np.random.default_rng(SEED + 100 + k), d, h)
        yk = fwd(init(np.random.default_rng(SEED + 200 + k), d, h), X)
        rk = np.random.default_rng(SEED + 300 + k)
        gk = np.stack([flat(loss_grad(pk, X[ii], yk[ii])[0])
                       for ii in (rk.choice(X.shape[0], 32, replace=False) for _ in range(nb_net))])
        xk = flat(gen(pk))
        xkn = float(np.linalg.norm(xk))
        vk = np.mean(gk ** 2, axis=0)
        inv = 1.0 / (np.sqrt(vk) + 1e-8)
        c_sign = np.array([float(-np.sign(g) @ xk) / (float(np.linalg.norm(np.sign(g))) * xkn) for g in gk])
        c_rms = np.array([float(-(g * inv) @ xk) / (float(np.linalg.norm(g * inv)) * xkn) for g in gk])
        worst_plain = max(worst_plain, max(abs(float(-g @ xk)) / (float(np.linalg.norm(g)) * xkn) for g in gk))
        gbar = flat(loss_grad(pk, X, yk)[0])
        pkf = flat(pk)
        euler_in = float(pkf[sl_in] @ gbar[sl_in])  # dL/dln(масштаб первого слоя); по тождеству равно сумме по W2
        euler_out = float(pkf[sl_out] @ gbar[sl_out])
        s1, s2 = summ(c_sign), summ(c_rms)
        rows_nets.append({"net": k, "sign_step_mean": s1["mean"], "sign_step_z": s1["z"],
                          "rms_step_mean": s2["mean"], "rms_step_z": s2["z"], "rms_step_share_positive": s2["share_positive"],
                          "euler_in": euler_in, "euler_out": euler_out,
                          "coords_with_zero_gradient_in_all_batches": int(np.sum(vk == 0))})
    zs = np.array([r["rms_step_z"] for r in rows_nets])
    ms_ = np.array([r["rms_step_mean"] for r in rows_nets])
    res["I_sign_across_nets"] = {
        "nets": n_nets, "batches_per_net": nb_net, "rows": rows_nets,
        "nets_z_above_2": int(np.sum(zs > 2)), "nets_z_below_minus_2": int(np.sum(zs < -2)),
        "nets_between": int(np.sum(np.abs(zs) <= 2)),
        "mean_of_net_means": float(ms_.mean()), "se_across_nets": float(ms_.std(ddof=1) / math.sqrt(n_nets)),
        "plain_step_max_abs_cos": worst_plain,
        "note": "сети и цели — другие случайные (сиды SEED+100+k и SEED+200+k), входы те же; масштаб шага — корень из "
                "среднего квадрата градиента по всем батчам этой сети; описательно, вердикта нет. "
                "Причина знака не проверялась"}
    chk("I: простой шаг ортогонален орбите на каждой из других сетей (|cos| < 1e-10)", worst_plain < 1e-10,
        "ошибка в градиенте или в касательном векторе: тождество Эйлера нарушилось бы на другой сети")
    chk("I: тождество Эйлера на других сетях: сумма theta*g по первому слою равна сумме по второму (1e-9)",
        all(abs(r["euler_in"] - r["euler_out"]) < 1e-9 * max(1.0, abs(r["euler_in"])) for r in rows_nets),
        "если разбиение параметров на «вход» и «выход» нейронов не то, суммы разошлись бы")

    marks = (5, 10) if STUB else (10, 25, 50)

    def run_traj(opt, lr, seq):
        p = flat(p0).copy()
        m = np.zeros(n_all)
        v = np.zeros(n_all)
        q0 = qval(p0)
        out = []
        for t in range(1, marks[-1] + 1):
            ii = seq[t - 1]
            g = flat(loss_grad(unflat(p, shapes), X[ii], y_all[ii])[0])
            if opt == "sgd":
                p = p - lr * g
            elif opt == "adam":
                m = 0.9 * m + 0.1 * g
                v = 0.999 * v + 0.001 * g * g
                p = p - lr * (m / (1 - 0.9 ** t)) / (np.sqrt(v / (1 - 0.999 ** t)) + 1e-8)
            else:
                raise ValueError(opt)
            if t in marks:
                out.append(qval(unflat(p, shapes)) - q0)
        return out

    steps = marks[-1]
    nseq = 8 if STUB else 200
    rngS = np.random.default_rng(SEED + 32)
    seqs = [[rngS.choice(X.shape[0], 32, replace=False) for _ in range(steps)] for _ in range(nseq)]
    lrs = {"adam": [1e-6, 1e-5, 1e-4, 1e-3], "sgd": [1e-5, 1e-4, 1e-3, 1e-2]}
    rowsI = {}
    for opt in ("adam", "sgd"):
        rowsI[opt] = []
        for lr in lrs[opt]:
            allq = np.array([run_traj(opt, lr, s) for s in seqs])  # последовательности x отметки шагов
            dq = allq[:, -1]
            se = float(dq.std(ddof=1) / math.sqrt(nseq))
            rms_marks = [float(np.sqrt(np.mean(allq[:, j] ** 2))) for j in range(len(marks))]
            rowsI[opt].append({"lr": lr, "steps": steps, "sequences": nseq, "mean_dQ": float(dq.mean()), "se": se,
                               "mean_over_se": float(dq.mean() / se) if se > 0 else None,
                               "rms_dQ": rms_marks[-1], "share_positive": float(np.mean(dq > 0)),
                               "mean_dQ_over_lr": float(dq.mean() / lr), "mean_dQ_over_lr2": float(dq.mean() / lr ** 2),
                               "marks": list(marks), "rms_dQ_at_marks": rms_marks,
                               "mean_dQ_at_marks": [float(allq[:, j].mean()) for j in range(len(marks))],
                               "exponent_in_steps": math.log(rms_marks[-1] / rms_marks[0]) / math.log(marks[-1] / marks[0])})

    def exponent(rows, i, j):
        a, b = rows[i], rows[j]
        return math.log(b["rms_dQ"] / a["rms_dQ"]) / math.log(b["lr"] / a["lr"])

    ex_adam, ex_sgd = exponent(rowsI["adam"], 0, 1), exponent(rowsI["sgd"], 0, 1)
    res["I_adam_vs_sgd"] = {"rows": rowsI, "exponent_adam": ex_adam, "exponent_sgd": ex_sgd,
                            "exponent_adam_extremes": exponent(rowsI["adam"], 0, 3),
                            "exponent_sgd_extremes": exponent(rowsI["sgd"], 0, 3),
                            "adam_mean_over_se_by_lr": [r["mean_over_se"] for r in rowsI["adam"]],
                            "note": "показатель — наклон log(корень из среднего квадрата dQ по последовательностям) по log "
                                    "шага между двумя меньшими шагами (extremes — между крайними); exponent_in_steps — тот "
                                    "же наклон по числу шагов (1 — согласованное накопление, 0,5 — блуждание); "
                                    "траектории из одной точки p0, цель — другая сеть, батчи по 32"}
    chk("I: у простого спуска типичный сдвиг Q за те же шаги растёт как квадрат шага (показатель 1,9–2,1)",
        1.9 < ex_sgd < 2.1,
        "будь у простого шага вклад первого порядка, показатель был бы около 1")
    chk("I: у Adam типичный сдвиг Q растёт как первая степень шага (показатель 0,9–1,1)",
        0.9 < ex_adam < 1.1,
        "будь шаг Adam ортогонален орбите в первом порядке, как простой шаг, показатель был бы около 2")

    # --- J. ES, квадрат шага: E[|g_in|^2 - |g_out|^2] = (1 + 1/N) D + |grad R|^2 (n_in - n_out) / N
    def reward(pf):
        return -float(np.mean((fwd(unflat(pf, shapes), Xs) - ys) ** 2))

    p0f = flat(p0)
    gR = -flat(loss_grad(p0, Xs, ys)[0])  # градиент награды R = -L
    gR2 = float(gR @ gR)
    D = float(gR[sl_in] @ gR[sl_in] - gR[sl_out] @ gR[sl_out])
    rngJ = np.random.default_rng(SEED + 33)
    sigJ = 1e-3
    rowsJ = []
    plan = [(4, 400, 100), (16, 200, 50), (64, 100, 20)] if STUB else [(4, 20000, 4000), (16, 10000, 2000),
                                                                    (64, 5000, 800), (256, 3000, 300)]
    for N, reps_lin, reps_fd in plan:
        pred = (1 + 1 / N) * D + gR2 * (n_in - n_out) / N
        wrong = D + gR2 * (n_in - n_out) / N  # без множителя (1 + 1/N)
        wrong2 = (1 + 1 / N) * D  # без члена с числами весов
        st_lin = np.zeros(reps_lin)
        for r in range(reps_lin):
            eps = rngJ.normal(0, 1, (N, n_all))
            gh = (eps @ gR) @ eps / N
            st_lin[r] = gh[sl_in] @ gh[sl_in] - gh[sl_out] @ gh[sl_out]
        st_fd = np.zeros(reps_fd)
        for r in range(reps_fd):
            eps = rngJ.normal(0, 1, (N, n_all))
            c = np.array([(reward(p0f + sigJ * e) - reward(p0f - sigJ * e)) / (2 * sigJ) for e in eps])
            gh = c @ eps / N
            st_fd[r] = gh[sl_in] @ gh[sl_in] - gh[sl_out] @ gh[sl_out]
        se_lin = float(st_lin.std(ddof=1) / math.sqrt(reps_lin))
        se_fd = float(st_fd.std(ddof=1) / math.sqrt(reps_fd))
        rowsJ.append({"pairs": N, "prediction": pred, "linearized_mean": float(st_lin.mean()), "linearized_se": se_lin,
                      "linearized_z": float((st_lin.mean() - pred) / se_lin), "repeats_linearized": reps_lin,
                      "finite_sigma_mean": float(st_fd.mean()), "finite_sigma_se": se_fd,
                      "finite_sigma_z": float((st_fd.mean() - pred) / se_fd), "repeats_finite_sigma": reps_fd,
                      "z_of_formula_without_1_over_N_factor": float((st_lin.mean() - wrong) / se_lin),
                      "z_of_formula_without_dimension_term": float((st_lin.mean() - wrong2) / se_lin)})
    res["J_es_squared_step"] = {"sigma": sigJ, "D_in_minus_out": D, "grad_reward_sq_norm": gR2,
                                "n_in_minus_n_out": n_in - n_out, "rows": rowsJ}
    chk("J: квадрат шага ES, линейная оценка: среднее сходится с формулой при каждом числе пар (4 ст. ошибки)",
        all(abs(r["linearized_z"]) < 4 for r in rowsJ),
        "неверная ковариация оценки: формула без члена с числами весов расходится со счётом на десятки ст. ошибок "
        "(записано в z_of_formula_without_dimension_term)")
    chk("J: квадрат шага ES, настоящая оценка при sigma = 0,001: среднее сходится с формулой (4 ст. ошибки)",
        all(abs(r["finite_sigma_z"]) < 4 for r in rowsJ),
        "если формула верна только для линейной награды, а при конечном sigma есть заметная поправка")
    chk("J: проверка различает формулы: без члена с числами весов расхождение больше 10 ст. ошибок при 4 и 16 парах",
        all(abs(r["z_of_formula_without_dimension_term"]) > 10 for r in rowsJ if r["pairs"] in (4, 16)),
        "если бы разброс был так велик, что счёт не отличал верную формулу от неверной")

    # --- K. разброс шума оценки ES вдоль орбиты при разных sigma (общие случайные числа)
    pairs = 16
    repsK = 60 if STUB else 2000
    sigmas = [1e-4, 1e-3, 1e-2, 5e-2]
    rngK = np.random.default_rng(SEED + 34)
    projK = {s: np.zeros(repsK) for s in sigmas}
    for r in range(repsK):
        eps = rngK.normal(0, 1, (pairs, n_all))
        pr = eps @ xhat_f
        for s in sigmas:
            c = np.array([(reward(p0f + s * e) - reward(p0f - s * e)) / (2 * s) for e in eps])
            projK[s][r] = float(c @ pr) / pairs
    pred_std = math.sqrt(gR2 / pairs)
    rowsK = []
    for s in sigmas:
        a = projK[s]
        rowsK.append({"sigma": s, "std_projection": float(a.std(ddof=1)), "prediction": pred_std,
                      "std_over_prediction": float(a.std(ddof=1) / pred_std), "mean": float(a.mean()),
                      "se_of_mean": float(a.std(ddof=1) / math.sqrt(repsK))})
    res["K_es_noise_vs_sigma"] = {"pairs": pairs, "repeats": repsK, "rows": rowsK}
    tolK = 0.5 if STUB else 0.10
    chk("K: разброс оценки ES вдоль орбиты равен |grad R| / sqrt(пар) при sigma = 0,0001, 0,001 и 0,01 (10 %)",
        all(abs(r["std_over_prediction"] - 1) < tolK for r in rowsK if r["sigma"] <= 1e-2),
        "будь разброс функцией sigma в малом (например, из-за изломов или округления), отношения разошлись бы")

    # --- L. инерция: отношение сдвига Q к простому шагу той же эффективной длины
    # Вывод. theta' = theta - eta * v', v' = beta * v + g. Обозначим <a, b>_ = <a_in, b_in> - <a_out, b_out>.
    # dQ = -2 eta <theta, v'>_ + eta^2 <v', v'>_;  <theta, g>_ = 0 точно (тождество Эйлера), поэтому
    # a' = <theta, v'>_ = beta * (a - eta * b), где a = <theta_пред, v>_, b = <v, v>_.
    # Постоянный градиент: v = g / (1 - beta), b = D / (1 - beta)^2, a = -beta * eta * b / (1 - beta),
    # dQ = eta^2 * b * (1 + beta) / (1 - beta) = eta_eff^2 * D * (1 + beta) / (1 - beta), eta_eff = eta / (1 - beta).
    # Независимый шум батчей xi: вклад в b равен D_шум / (1 - beta^2), и dQ = eta_eff^2 * D_шум — без множителя.
    def q_exact(pf):
        return math.fsum((pf[sl_in] ** 2).tolist()) - math.fsum((pf[sl_out] ** 2).tolist())

    def d_of(g):
        return float(g[sl_in] @ g[sl_in] - g[sl_out] @ g[sl_out])

    def grad_full(pf):
        return flat(loss_grad(unflat(pf, shapes), X, y_all)[0])

    # точное тождество простого шага: Q(theta - eta g) - Q(theta) = eta^2 D(g) на каждом шаге, шаг не мал
    etaB = 1e-3
    p = p0f.copy()
    sumD = 0.0
    for t in range(50):
        g = grad_full(p)
        sumD += d_of(g)
        p = p - etaB * g
    ident_dev = abs((q_exact(p) - q_exact(p0f)) / (etaB ** 2 * sumD) - 1)

    flow = 1e-3  # длина пробега в единицах времени градиентного потока: число шагов * eta_eff
    D_start = d_of(grad_full(p0f))
    rowsL = []
    for beta in (0.5, 0.9, 0.99):
        T = int(round(30 / (1 - beta)))  # 15 времён памяти на разгон и 15 — окно
        half = T // 2
        e2 = flow / T
        eta = e2 * (1 - beta)
        p = p0f.copy()
        vel = np.zeros(n_all)
        sD_m, q_half_m = 0.0, None
        for t in range(T):
            if t == half:
                q_half_m = q_exact(p)
            g = grad_full(p)
            if t >= half:
                sD_m += d_of(g)
            vel = beta * vel + g
            p = p - eta * vel
        dq_m = q_exact(p) - q_half_m
        # простой спуск с шагом eta_eff из той же точки, то же число шагов, то же окно
        p = p0f.copy()
        sD_p, q_half_p = 0.0, None
        for t in range(T):
            if t == half:
                q_half_p = q_exact(p)
            g = grad_full(p)
            if t >= half:
                sD_p += d_of(g)
            p = p - e2 * g
        dq_p = q_exact(p) - q_half_p
        D_end = d_of(grad_full(p))
        fac = (1 + beta) / (1 - beta)
        rowsL.append({"beta": beta, "steps": T, "window": T - half, "eta": eta, "eta_eff": e2, "flow_time": flow,
                      "dQ_window_momentum": dq_m, "dQ_window_plain": dq_p, "ratio": dq_m / dq_p,
                      "prediction_ratio": fac, "ratio_over_prediction": dq_m / dq_p / fac,
                      "ratio_over_wrong_1_over_1mb": dq_m / dq_p * (1 - beta),
                      "ratio_over_wrong_1_over_1mb_squared": dq_m / dq_p * (1 - beta) ** 2,
                      "plain_over_identity": dq_p / (e2 ** 2 * sD_p),
                      "momentum_over_formula_on_its_path": dq_m / (fac * e2 ** 2 * sD_m),
                      "D_start": D_start, "D_end_plain": D_end, "D_rel_change": D_end / D_start - 1})
    res["L_momentum"] = {"rows": rowsL, "identity_big_step_rel_dev": ident_dev, "identity_big_step_eta": etaB,
                         "note": "полный градиент на всех входах; окно — вторая половина шагов; длина пробега мала, "
                                 "чтобы градиент не успел измениться (D_rel_change); Q — точной суммой (math.fsum)"}
    chk("L: точное тождество простого шага: сдвиг Q за 50 шагов длиной 0,001 равен eta^2 * сумма D (1e-8)",
        ident_dev < 1e-8,
        "если Q не сохраняется в первом порядке точно (пороги первого слоя не входят в Q, градиент разложен по блокам "
        "неверно), сдвиг отличался бы от суммы на величину первого порядка")
    chk("L: на длине пробега D меняется меньше чем на 3 % (установившийся режим законен)",
        all(abs(r["D_rel_change"]) < 0.03 for r in rowsL),
        "если градиент заметно меняется на длине пробега, сравнение с установившимся режимом незаконно "
        "(так провалился первый вариант этой проверки на заглушке)")
    chk("L: инерция: отношение сдвига Q к простому шагу той же эффективной длины равно (1 + beta) / (1 - beta) (1 %)",
        all(abs(r["ratio_over_prediction"] - 1) < 0.01 for r in rowsL),
        "неверный множитель: 1 / (1 - beta) или 1 / (1 - beta)^2 дали бы при beta = 0,9 отношение 10 или 100 вместо 19")
    chk("L: простой шаг в окне: сдвиг Q равен eta_eff^2 * сумма D вдоль пути (1e-3)",
        all(abs(r["plain_over_identity"] - 1) < 1e-3 for r in rowsL),
        "если разность Q на малых шагах тонет в округлении, отношения выше ничего не значат")

    # L2. инерция и шум батчей: сдвиг за шаг = eta_eff^2 * ((1 + beta) / (1 - beta) * D_ср + D_шум).
    # Простой шаг на тех же батчах даёт eta_eff^2 * (D_ср + D_шум) точно (тождество), поэтому парная разность
    # «инерция минус простой шаг» должна быть eta_eff^2 * ((1 + beta) / (1 - beta) - 1) * D_ср — без оценки D_шум.
    bs2 = 4  # малый батч: шум градиента сравним со средним, две формулы расходятся в разы
    rngL = np.random.default_rng(SEED + 37)
    nb2 = 2000 if STUB else 20000
    dvals = np.array([d_of(flat(loss_grad(p0, X[ii], y_all[ii])[0]))
                      for ii in (rngL.choice(X.shape[0], bs2, replace=False) for _ in range(nb2))])
    D_batch = float(dvals.mean())
    D_batch_se = float(dvals.std(ddof=1) / math.sqrt(nb2))
    D_noise = D_batch - D_start
    rowsL2 = []
    for beta, ns in ((0.5, 40 if STUB else 400), (0.9, 20 if STUB else 200), (0.99, 6 if STUB else 60)):
        T = int(round(30 / (1 - beta)))
        half = T // 2
        e2 = flow / T
        eta = e2 * (1 - beta)
        vals_m = np.zeros(ns)
        vals_p = np.zeros(ns)
        for s_ in range(ns):
            p = p0f.copy()
            pq = p0f.copy()
            vel = np.zeros(n_all)
            q_half_m = q_half_p = None
            for t in range(T):
                if t == half:
                    q_half_m, q_half_p = q_exact(p), q_exact(pq)
                ii = rngL.choice(X.shape[0], bs2, replace=False)
                vel = beta * vel + flat(loss_grad(unflat(p, shapes), X[ii], y_all[ii])[0])
                p = p - eta * vel
                pq = pq - e2 * flat(loss_grad(unflat(pq, shapes), X[ii], y_all[ii])[0])  # простой шаг на тех же батчах
            vals_m[s_] = (q_exact(p) - q_half_m) / (T - half) / e2 ** 2
            vals_p[s_] = (q_exact(pq) - q_half_p) / (T - half) / e2 ** 2
        fac = (1 + beta) / (1 - beta)

        def mse(a_):
            return float(a_.mean()), float(a_.std(ddof=1) / math.sqrt(len(a_)))

        m_m, se_m = mse(vals_m)
        m_p, se_p = mse(vals_p)
        m_d, se_d = mse(vals_m - vals_p)          # ожидается (fac - 1) * D_ср
        m_n, se_n = mse(vals_m - fac * vals_p)    # «множитель на весь градиент» ожидал бы здесь ноль
        rowsL2.append({"beta": beta, "steps": T, "sequences": ns, "eta_eff": e2,
                       "momentum_per_step_over_eta_eff2": m_m, "momentum_se": se_m,
                       "plain_per_step_over_eta_eff2": m_p, "plain_se": se_p,
                       "momentum_minus_plain": m_d, "momentum_minus_plain_se": se_d,
                       "prediction_momentum_minus_plain": (fac - 1) * D_start,
                       "momentum_minus_plain_over_prediction": m_d / ((fac - 1) * D_start),
                       "momentum_minus_factor_times_plain": m_n, "momentum_minus_factor_times_plain_se": se_n,
                       "naive_full_factor": fac * m_p, "ratio_momentum_to_plain": m_m / m_p, "factor": fac,
                       "plain_prediction_from_separate_batches": D_batch})
    res["L2_momentum_minibatch"] = {"rows": rowsL2, "D_mean_gradient": D_start, "D_batch_mean": D_batch,
                                    "D_batch_se": D_batch_se, "D_noise": D_noise, "D_noise_over_D_mean": D_noise / D_start,
                                    "batches_for_D": nb2, "batch_size": bs2,
                                    "note": "D_шум = E[D(градиент батча)] - D(полный градиент); сдвиги — в единицах "
                                            "eta_eff^2 на шаг; батчи независимы от шага к шагу; простой шаг идёт на тех "
                                            "же батчах, что шаг с инерцией"}
    tolL2 = 0.03  # запас на изменение D вдоль пробега (около 1 %, см. D_rel_change)
    chk("L2: инерция с шумом батчей: разность с простым шагом на тех же батчах равна "
        "eta_eff^2 * ((1 + beta) / (1 - beta) - 1) * D_ср (4 ст. ошибки + 3 %)",
        all(abs(r["momentum_minus_plain"] - r["prediction_momentum_minus_plain"])
            < 4 * r["momentum_minus_plain_se"] + tolL2 * abs(r["prediction_momentum_minus_plain"]) for r in rowsL2),
        "если множитель инерции относится и к шуму батчей, разность была бы больше на ((1 + beta) / (1 - beta) - 1) * "
        "D_шум — при D_шум порядка D_ср это разы")
    chk("L2: проверка различает формулы: «множитель на весь градиент» расходится со счётом при каждом beta "
        "(больше 4 ст. ошибок + 3 %)",
        all(abs(r["momentum_minus_factor_times_plain"])
            > 4 * r["momentum_minus_factor_times_plain_se"] + tolL2 * abs(r["naive_full_factor"]) for r in rowsL2),
        "если шум батчей мал рядом со средним градиентом, две формулы неразличимы и проверка L2 ничего не говорит")
    chk("L2: простой шаг на тех же батчах: сдвиг за шаг сходится с eta_eff^2 * E[D(градиент батча)] по отдельной "
        "выборке батчей (4 ст. ошибки + 3 %)",
        all(abs(r["plain_per_step_over_eta_eff2"] - D_batch)
            < 4 * math.hypot(r["plain_se"], D_batch_se) + tolL2 * abs(D_batch) for r in rowsL2),
        "если сдвиг простого шага на траектории не равен eta^2 * D градиента батча, тождество нарушено шумом батчей")

    # --- M. безопасные мутации: SM-G-SUM и SM-G-SO (2 x 2: полная матрица / диагональ, с корнем / без корня)
    I_n = Xs.shape[0]
    rngM = np.random.default_rng(SEED + 35)
    nm = 8 if STUB else 40
    deltas = [rngM.normal(0, 1, n_all) for _ in range(nm)]
    lams = (1.0 / 3.0, 3.0, 16.0)

    def gvec(lm):
        g = np.ones(n_all)
        g[sl_in] = lm
        g[sl_out] = 1.0 / lm
        return g

    grp = np.full(n_all, 2)  # группы симметрии: 0 — веса и пороги первого слоя (g = lambda), 1 — веса второго
    grp[sl_in] = 0           # (g = 1 / lambda), 2 — остальное (g = 1)
    grp[sl_out] = 1
    same_grp = grp[:, None] == grp[None, :]

    def sens(Jm, dlt, kind):
        if kind == "sum":
            return np.abs(Jm.sum(0)) / I_n
        matrix, root = kind.split("_")
        H = 2.0 * (Jm.T @ Jm) / I_n  # матрица вторых производных расхождения (ур. 1 у Lehman) в нуле
        if matrix == "full":
            Hd = H @ dlt
        elif matrix == "block":  # недиагональные блоки между группами с разным g обнулены
            Hd = (H * same_grp) @ dlt
        elif matrix == "diag":
            Hd = np.diag(H) * dlt
        else:
            raise ValueError(kind)
        if root == "root":
            return np.sqrt(np.abs(Hd))
        if root == "noroot":
            return np.abs(Hd)
        raise ValueError(kind)

    kinds = ["sum", "full_root", "block_root", "diag_root", "full_noroot", "block_noroot", "diag_noroot"]
    rowsM = {}
    for kind in kinds:
        # множитель: средний квадрат изменения выхода в базовой точке около 0,01 (подбор по первой мутации)
        s0_first = sens(J0, deltas[0], kind)
        pos = s0_first[s0_first > 0]
        floor0 = 0.05 * float(np.median(pos))
        raw = np.where(s0_first > floor0, deltas[0] / np.maximum(s0_first, 1e-300), 0.0)
        a = 1.0
        for _ in range(60):
            ch = float(np.mean((fwd(unflat(p0f + a * raw, shapes), Xs) - y0) ** 2))
            if ch > 0.02:
                a /= 1.5
            elif ch < 0.005:
                a *= 1.5
            else:
                break
        rows = []
        for lm in lams:
            g = gvec(lm)
            pl = p0f * g
            Jl = jacobian(unflat(pl, shapes), Xs)
            md, ms, viol = 0.0, 0.0, 0.0
            devs = []
            for dlt in deltas:
                s0 = sens(J0, dlt, kind)
                sl_ = sens(Jl, dlt, kind)
                pos = s0[s0 > 0]
                fl = 0.05 * float(np.median(pos))
                mask = s0 > fl  # набор мутируемых весов взят в базовой точке и один и тот же на орбите
                m0 = np.where(mask, a * dlt / np.maximum(s0, 1e-300), 0.0)
                ml = np.where(mask, a * dlt / np.maximum(sl_, 1e-300), 0.0)
                ya = fwd(unflat(pl + ml, shapes), Xs)
                yb = fwd(unflat(p0f + m0, shapes), Xs)
                md = max(md, float(np.max(np.abs(ya - yb))))
                ms = max(ms, float(np.mean((yb - y0) ** 2)))
                want = g * m0
                rel = (np.abs(ml - want) / np.maximum(np.abs(want), 1e-300))[mask]
                viol = max(viol, float(np.max(rel)))
                devs.append(rel)
            rows.append({"lambda": lm, "max_abs_output_diff": md, "max_mean_sq_output_change": ms,
                         "max_rel_deviation_from_g_times_mutation": viol,
                         "median_rel_deviation_from_g_times_mutation": float(np.median(np.concatenate(devs)))})
        rowsM[kind] = {"multiplier": a, "rows": rows}
    res["M_safe_mutations"] = {"mutations": nm, "inputs": I_n, "output_scale": float(np.max(np.abs(y0))), "variants": rowsM,
                               "note": "ковариантность: мутация в точке g*theta равна g*(мутация в theta), тогда выход после "
                                       "мутации один и тот же в любой точке орбиты"}

    def all_same(kind):
        return all(r["max_abs_output_diff"] < 1e-9 for r in rowsM[kind]["rows"])

    def all_diff(kind):
        return all(r["max_abs_output_diff"] > 1e-3 for r in rowsM[kind]["rows"])

    chk("M: SM-G-SUM: выход после мутации один и тот же в любой точке орбиты (1e-9)", all_same("sum"),
        "если сумма градиентов по входам не однородна первой степени по масштабу, выходы разошлись бы")
    chk("M: SM-G-SO (полная матрица, с корнем): выход в разных точках орбиты разный (> 1e-3)", all_diff("full_root"),
        "будь вариант SM-G-SO ковариантен, выходы совпали бы до округления")
    chk("M: блоки по группам симметрии, с корнем: выход один и тот же (1e-9)", all_same("block_root"),
        "если причина нарушения — корень (версия третьего арбитра), выходы разошлись бы и при блочной матрице; "
        "совпадение значит, что ломает ковариантность смешение координат из групп с разным g")
    chk("M: диагональ матрицы, с корнем: выход один и тот же (1e-9)", all_same("diag_root"),
        "если причина нарушения — корень (версия третьего арбитра), выходы разошлись бы и при диагональной матрице")
    chk("M: полная матрица, без корня: выход разный (> 1e-3)", all_diff("full_noroot"),
        "если бы снятие корня чинило ковариантность (причина — корень), выходы совпали бы")
    chk("M: блоки по группам симметрии, без корня: выход разный (> 1e-3)", all_diff("block_noroot"),
        "если корень на ковариантность не влияет, выходы совпали бы и без него")
    chk("M: диагональ матрицы, без корня: выход разный (> 1e-3)", all_diff("diag_noroot"),
        "если корень на ковариантность не влияет, выходы совпали бы и без него")
    chk("M: мутации не вырождены и умеренны (средний квадрат изменения выхода от 1e-6 до 10) во всех вариантах",
        all(1e-6 < r["max_mean_sq_output_change"] < 10 for k in kinds for r in rowsM[k]["rows"]),
        "слишком малые мутации дали бы совпадение выходов у любого варианта, слишком большие — шум")

    # --- N. причина расхождения сноса при цели «другая сеть»: замороженный рисунок активаций против настоящего
    Z1b = Xs @ p0[0].T + p0[1]
    A1b = relu(Z1b)
    Z2b = A1b @ p0[2].T + p0[3]
    M1 = (Z1b > 0).astype(float)
    M2 = (Z2b > 0).astype(float)
    froz_dev = float(np.max(np.abs(fwd_frozen(p0, Xs, M1, M2) - y0)))
    hh = 0.05
    Mn = 300 if STUB else 40000
    sigN = [1e-3, 1e-2, 5e-2]
    rngN = np.random.default_rng(SEED + 36)
    pp, pm = flat(scaled(p0, math.exp(hh))), flat(scaled(p0, math.exp(-hh)))
    keys = ["true_self", "true_other", "frozen_self", "frozen_other"]
    acc = {s: {k: np.zeros(Mn) for k in keys} for s in sigN}
    shift = {s: {"true": np.zeros(Mn), "frozen": np.zeros(Mn)} for s in sigN}  # среднее по входам (f - y) * чётная часть сдвига
    r0 = (y0 - ys)
    for m in range(Mn):
        e = rngN.normal(0, 1, n_all)
        for s in sigN:
            for sgn in (1.0, -1.0):
                dp = sgn * s * e
                ft_p = fwd(unflat(pp + dp, shapes), Xs)
                ft_m = fwd(unflat(pm + dp, shapes), Xs)
                ff_p = fwd_frozen(unflat(pp + dp, shapes), Xs, M1, M2)
                ff_m = fwd_frozen(unflat(pm + dp, shapes), Xs, M1, M2)
                acc[s]["true_self"][m] += -0.5 * (np.mean((ft_p - y0) ** 2) - np.mean((ft_m - y0) ** 2)) / (2 * hh)
                acc[s]["true_other"][m] += -0.5 * (np.mean((ft_p - ys) ** 2) - np.mean((ft_m - ys) ** 2)) / (2 * hh)
                acc[s]["frozen_self"][m] += -0.5 * (np.mean((ff_p - y0) ** 2) - np.mean((ff_m - y0) ** 2)) / (2 * hh)
                acc[s]["frozen_other"][m] += -0.5 * (np.mean((ff_p - ys) ** 2) - np.mean((ff_m - ys) ** 2)) / (2 * hh)
                fb_t = fwd(unflat(p0f + dp, shapes), Xs)
                fb_f = fwd_frozen(unflat(p0f + dp, shapes), Xs, M1, M2)
                shift[s]["true"][m] += 0.5 * float(np.mean(r0 * (fb_t - y0)))
                shift[s]["frozen"][m] += 0.5 * float(np.mean(r0 * (fb_f - y0)))
    rowsN = []
    for s in sigN:
        pred = -s ** 2 * (G2 - G1) * math.sinh(2 * hh) / hh
        row = {"sigma": s, "h": hh, "draws": Mn, "prediction_first_order": pred}
        for k in keys:
            a = acc[s][k]
            row[k] = float(a.mean())
            row[k + "_se"] = float(a.std(ddof=1) / math.sqrt(Mn))
            row[k + "_over_prediction"] = float(a.mean() / pred)
        dfz = acc[s]["frozen_other"] - acc[s]["frozen_self"]
        dtr = acc[s]["true_other"] - acc[s]["frozen_other"]
        dts = acc[s]["true_self"] - acc[s]["frozen_self"]
        row["frozen_other_minus_self"] = float(dfz.mean())
        row["frozen_other_minus_self_se"] = float(dfz.std(ddof=1) / math.sqrt(Mn))
        row["true_minus_frozen_other"] = float(dtr.mean())
        row["true_minus_frozen_other_se"] = float(dtr.std(ddof=1) / math.sqrt(Mn))
        row["true_minus_frozen_self"] = float(dts.mean())
        row["true_minus_frozen_self_se"] = float(dts.std(ddof=1) / math.sqrt(Mn))
        for k in ("true", "frozen"):
            a = shift[s][k]
            row["weighted_mean_shift_" + k] = float(a.mean())
            row["weighted_mean_shift_" + k + "_se"] = float(a.std(ddof=1) / math.sqrt(Mn))
        # сколько пар (вход, нейрон) лежит ближе трёх стандартных отклонений возмущения от излома
        near1 = int(np.sum(np.abs(Z1b) < 3 * s * np.sqrt(np.sum(Xs ** 2, 1, keepdims=True) + 1.0)))
        near2 = int(np.sum(np.abs(Z2b) < 3 * s * np.sqrt(np.sum(A1b ** 2, 1, keepdims=True) + 1.0)))
        row["pairs_near_kink_layer1"] = near1
        row["pairs_near_kink_layer2"] = near2
        row["pairs_total_per_layer"] = int(Z1b.size)
        rowsN.append(row)
    def slope(key, i, j):
        a_, b_ = abs(rowsN[i][key]), abs(rowsN[j][key])
        return math.log(b_ / a_) / math.log(rowsN[j]["sigma"] / rowsN[i]["sigma"]) if a_ > 0 and b_ > 0 else None

    ex_shift = slope("weighted_mean_shift_true", 0, 1)
    ex_shift_hi = slope("weighted_mean_shift_true", 1, 2)
    ex_kink_hi = slope("true_minus_frozen_other", 1, 2)
    res["N_kink_order"] = {"exponent_weighted_shift_sigma_0.001_to_0.01": ex_shift,
                           "exponent_weighted_shift_sigma_0.01_to_0.05": ex_shift_hi,
                           "exponent_true_minus_frozen_other_sigma_0.01_to_0.05": ex_kink_hi,
                           "weighted_shift_true_over_se_at_smallest_sigma":
                               rowsN[0]["weighted_mean_shift_true"] / rowsN[0]["weighted_mean_shift_true_se"],
                           "note": "вклад изломов в средний сдвиг выхода: доля входов у излома ~ sigma, величина сдвига "
                                   "у излома ~ sigma, итого ~ sigma^2 — тот же порядок, что у первой поправки"}
    res["N_kinks"] = {"rows": rowsN, "frozen_net_equals_true_at_base_max_abs": froz_dev,
                      "note": "true — настоящая сеть; frozen — рисунок активаций заморожен в базовой точке; self — цель равна "
                              "выходу сети; other — цель — другая сеть. weighted_mean_shift — среднее по входам "
                              "(f - y) * (чётная по шуму часть сдвига выхода) в базовой точке"}
    zN = 6.0 if STUB else 4.0
    chk("N: замороженная сеть совпадает с настоящей в базовой точке (1e-12)", froz_dev < 1e-12,
        "ошибка в масках: тогда сравнение замороженной и настоящей сети ничего не значит")
    chk("N: при замороженном рисунке снос одинаков для двух целей при каждом sigma (4 ст. ошибки разности)",
        all(abs(r["frozen_other_minus_self"]) < zN * r["frozen_other_minus_self_se"] for r in rowsN),
        "если бы зависимость от цели шла не только через смену рисунка активаций, разность была бы отлична от нуля")
    chk("N: при замороженном рисунке и цели «другая сеть» снос при sigma = 0,001 сходится с первой поправкой "
        "(4 ст. ошибки или 3 %)",
        abs(rowsN[0]["frozen_other"] - rowsN[0]["prediction_first_order"])
        < max(zN * rowsN[0]["frozen_other_se"], 0.03 * abs(rowsN[0]["prediction_first_order"])),
        "если первая поправка неверна и без изломов")
    chk("N: у настоящей сети снос для цели «другая сеть» отличается от замороженной хотя бы при одном sigma "
        "(больше 4 ст. ошибок)",
        STUB or any(abs(r["true_minus_frozen_other"]) > 4 * r["true_minus_frozen_other_se"] for r in rowsN),
        "если прежнее расхождение (отношения 1,230 и 0,606 во второй проверке) было шумом счёта, разности не будет")
    chk("N: взвешенный сдвиг выхода настоящей сети растёт как квадрат sigma (показатель 1,5–2,5 между 0,001 и 0,01)",
        ex_shift is not None and 1.5 < ex_shift < 2.5,
        "будь вклад изломов старшего порядка (sigma^3 и выше), показатель был бы 3 и больше, и расхождение "
        "исчезало бы рядом с первой поправкой при малом sigma")
    chk("N: взвешенный сдвиг выхода при замороженном рисунке неотличим от нуля при каждом sigma (4 ст. ошибки)",
        all(abs(r["weighted_mean_shift_frozen"]) < zN * r["weighted_mean_shift_frozen_se"] for r in rowsN),
        "если среднее изменение выхода полилинейной сети при независимом шуме слоёв не ноль, вывод о причине неверен")

    res["checks"] = checks
    res["checks_can_fail_by"] = fail_modes
    bad = [k for k, v_ in checks.items() if not v_]
    res["checks_failed"] = bad
    res["seconds"] = round(time.time() - t_start, 1)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("проверок:", len(checks), "| не прошло:", bad, "| секунд:", res["seconds"])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
