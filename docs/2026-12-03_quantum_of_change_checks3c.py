#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«Квант изменения», повтор на других сетях (КВ-1): вклад изломов ReLU в снос сглаженной цели вдоль орбиты.

Зачем. Третья проверка и довесок 3b (gha_out/quant_checks3/, gha_out/quant_checks3b/) нашли причину расхождения
сноса с первой поправкой — изломы ReLU — на одной сети и одной цели. По правилу проекта вывод без повтора на других
объектах «установленным» не называют (замечание независимой проверки заметки КВ-1, № 17). Кроме того, знак вклада
изломов на второй сети (заглушка в сессии, json нет) был обратным; чисел внешнего счёта для этого нет (замечание № 13).

Что считается.
  0. Сверка копии формул с довеском 3b: на исходной сети и 200 тысячах его входов отношение вклада изломов K
     к первой поправке F при sigma = 0,001 и 0,01 должно совпасть с checks3b.json.
  A. Три другие сети, sigma = 0,01, 256 входов, Монте-Карло с общими розыгрышами (как блок N третьей проверки):
     у сети с замороженным рисунком активаций снос равен первой поправке и при цели «другая сеть».
  B. Там же: формула вклада изломов (моменты по слоям) сходится с Монте-Карло.
  C. 20 других сетей, 204 800 свежих входов (800 блоков по 256), формула без Монте-Карло: знак и величина K / F.
  D. Там же: отношение K / F при sigma = 0,001 и 0,01 близко (вклад изломов порядка sigma^2 и на других сетях).
  E. Там же, блоки по 256 входов: доля блоков, где полный снос F + K смотрит против первой поправки.
Сети: 8–16–16–1, ReLU, тот же закон инициализации, что в трёх проверках; у каждой сети своя цель — другая случайная
сеть. Это расчёт формул на случайных необученных сетях, не опыт: вердикта и предрегистрации нет.

Мои ожидания до счёта (записаны в journal/DECISIONS.md до запуска): A — 0,95; B — 0,85; C («оба знака, не меньше
трёх сетей каждого из 20») — 0,7; D — 0,8.

Запуск: python3 docs/2026-12-03_quantum_of_change_checks3c.py <out.json> <checks3b.json> [--stub]
Код выхода 1, если не прошла хоть одна внутренняя проверка.
"""
import json
import math
import sys
import time

import numpy as np

SEED = 20261203
STUB = "--stub" in sys.argv
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT, REF = ARGS[0], ARGS[1]
HH = 0.05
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
    """Та же сеть с замороженным рисунком активаций: маски взяты в базовой точке и не меняются."""
    W1, b1, W2, b2, W3, b3 = p
    return (((X @ W1.T + b1) * M1) @ W2.T + b2) * M2 @ W3.T + b3


def scaled(p, lm):
    W1, b1, W2, b2, W3, b3 = p
    return [W1 * lm, b1 * lm, W2 / lm, b2, W3, b3]


def flat(p):
    return np.concatenate([a.ravel() for a in p])


def unflat(v, shapes):
    out, i = [], 0
    for s in shapes:
        n = int(np.prod(s))
        out.append(v[i:i + n].reshape(s))
        i += n
    return out


_erfc = np.vectorize(math.erfc, otypes=[float])


def ndtr(t):
    """Функция распределения нормального закона; вне |t| < 9 — точные 0 и 1 (ошибка меньше 1e-18)."""
    t = np.asarray(t, dtype=float)
    out = np.where(t > 0, 1.0, 0.0)
    m = np.abs(t) < 9.0
    if m.any():
        out[m] = 0.5 * _erfc(-t[m] / math.sqrt(2.0))
    return out


def phi(t):
    return np.exp(-0.5 * t * t) / math.sqrt(2.0 * math.pi)


def relu_mean(mu, sd):
    t = mu / sd
    return mu * ndtr(t) + sd * phi(t)


def relu_second(mu, sd):
    t = mu / sd
    return (mu * mu + sd * sd) * ndtr(t) + mu * sd * phi(t)


def mean_shift(p, Xn, sigma):
    """E[f(theta + sigma * eps, x)] - f(theta, x) по каждому входу (как в довеске 3b: первый слой точно,
    второй — гауссово замыкание по точным среднему и дисперсии)."""
    W1, b1, W2, b2, W3, b3 = p
    z1 = Xn @ W1.T + b1
    s1 = sigma * np.sqrt(np.sum(Xn ** 2, 1, keepdims=True) + 1.0)
    m1 = relu_mean(z1, s1)
    q1 = relu_second(z1, s1)
    var1 = np.maximum(q1 - m1 * m1, 0.0)
    z2 = relu(z1) @ W2.T + b2
    mu2 = m1 @ W2.T + b2
    v2 = var1 @ (W2 ** 2).T + sigma ** 2 * (np.sum(q1, 1, keepdims=True) + 1.0)
    m2 = relu_mean(mu2, np.sqrt(v2))
    f = relu(z2) @ W3.T + b3
    return ((m2 @ W3.T + b3) - f).ravel(), f.ravel()


def weighted_shift(p, Xn, yn, sigma):
    sh, f = mean_shift(p, Xn, sigma)
    return (f - yn.ravel()) * sh  # по входам


def g1g2_rows(p, Xn):
    W1, b1, W2, b2, W3, b3 = p
    Z1 = Xn @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    D2 = (Z2 > 0) * W3
    D1 = (D2 @ W2) * (Z1 > 0)
    return np.sum(D1 ** 2, 1) * (np.sum(Xn ** 2, 1) + 1.0), np.sum(D2 ** 2, 1) * np.sum(A1 ** 2, 1)


def kink_rows(p, Xn, yn, sigma):
    """По входам: вклад изломов в снос при цели yn, -2 dS/dln(lambda) центральной разностью с шагом HH."""
    a = weighted_shift(scaled(p, math.exp(HH)), Xn, yn, sigma)
    b = weighted_shift(scaled(p, math.exp(-HH)), Xn, yn, sigma)
    return -2.0 * (a - b) / (2 * HH)


def first_order_rows(p, Xn, sigma):
    """По входам: первая поправка к сносу, -sigma^2 (G2 - G1) sinh(2h)/h (та же разностная форма, что в проверке 3)."""
    g1, g2 = g1g2_rows(p, Xn)
    return -sigma ** 2 * (g2 - g1) * math.sinh(2 * HH) / HH


def monte_carlo(p, target, Xs, sigma, draws, rng):
    """Снос вдоль орбиты у настоящей и замороженной сети, цели «своя» и «другая», общие розыгрыши и зеркальные пары."""
    shapes = [a.shape for a in p]
    y0 = fwd(p, Xs)
    ys = fwd(target, Xs)
    Z1 = Xs @ p[0].T + p[1]
    Z2 = relu(Z1) @ p[2].T + p[3]
    M1, M2 = (Z1 > 0).astype(float), (Z2 > 0).astype(float)
    pp, pm = flat(scaled(p, math.exp(HH))), flat(scaled(p, math.exp(-HH)))
    n_all = pp.size
    keys = ["true_self", "true_other", "frozen_self", "frozen_other"]
    acc = {k: np.zeros(draws) for k in keys}
    for m in range(draws):
        e = rng.normal(0, 1, n_all)
        for sgn in (1.0, -1.0):
            dp = sgn * sigma * e
            ft_p = fwd(unflat(pp + dp, shapes), Xs)
            ft_m = fwd(unflat(pm + dp, shapes), Xs)
            ff_p = fwd_frozen(unflat(pp + dp, shapes), Xs, M1, M2)
            ff_m = fwd_frozen(unflat(pm + dp, shapes), Xs, M1, M2)
            acc["true_self"][m] += -0.5 * (np.mean((ft_p - y0) ** 2) - np.mean((ft_m - y0) ** 2)) / (2 * HH)
            acc["true_other"][m] += -0.5 * (np.mean((ft_p - ys) ** 2) - np.mean((ft_m - ys) ** 2)) / (2 * HH)
            acc["frozen_self"][m] += -0.5 * (np.mean((ff_p - y0) ** 2) - np.mean((ff_m - y0) ** 2)) / (2 * HH)
            acc["frozen_other"][m] += -0.5 * (np.mean((ff_p - ys) ** 2) - np.mean((ff_m - ys) ** 2)) / (2 * HH)
    out = {}
    for k in keys:
        out[k] = float(acc[k].mean())
        out[k + "_se"] = float(acc[k].std(ddof=1) / math.sqrt(draws))
    kink = (acc["true_other"] - acc["frozen_other"]) - (acc["true_self"] - acc["frozen_self"])
    out["kink"] = float(kink.mean())
    out["kink_se"] = float(kink.std(ddof=1) / math.sqrt(draws))
    dev = acc["true_other"] - acc["frozen_other"]
    out["true_minus_frozen_other"] = float(dev.mean())
    out["true_minus_frozen_other_se"] = float(dev.std(ddof=1) / math.sqrt(draws))
    return out


def main():
    t_start = time.time()
    d, h = 8, 16
    ref = json.load(open(REF, encoding="utf-8"))
    res = {"script": "docs/2026-12-03_quantum_of_change_checks3c.py", "seed": SEED, "stub": STUB,
           "numpy": np.__version__, "python": sys.version.split()[0], "reference": REF, "h": HH}
    sig = [1e-3, 1e-2]

    # --- 0. копия формул та же, что в довеске 3b: исходная сеть, исходная цель, входы большого набора довеска
    rng = np.random.default_rng(SEED + 1)  # тот же поток, что в проверках: сначала входы, потом сеть
    rng.normal(0, 1, (200 if STUB else 2000, d))
    p_orig = init(rng, d, h)
    t_orig = init(np.random.default_rng(SEED + 21), d, h)
    n_ref = 20000 if STUB else 200000
    Xr = np.random.default_rng(SEED + 40).normal(0, 1, (n_ref, d))
    yr = fwd(t_orig, Xr)
    rows0 = []
    ref_rows = {r["sigma"]: r for r in ref["S_many_inputs"]["rows"]}
    for s in sig:
        k = float(np.mean(kink_rows(p_orig, Xr, yr, s)))
        f1 = float(np.mean(first_order_rows(p_orig, Xr, s)))
        rows0.append({"sigma": s, "K_over_first_order": k / f1,
                      "reference_K_over_first_order": ref_rows[s]["K_over_first_order"]})
    res["0_copy_check"] = {"inputs": n_ref, "rows": rows0, "reference_stub": ref.get("stub")}
    chk("0: копия формул воспроизводит довесок 3b на исходной сети (отношение K к первой поправке, 1e-9)",
        bool(ref.get("stub")) == STUB and int(ref["S_many_inputs"]["inputs"]) == n_ref
        and all(abs(r["K_over_first_order"] / r["reference_K_over_first_order"] - 1) < 1e-9 for r in rows0),
        "если при переносе формул в этот файл что-то изменилось, числа разойдутся с checks3b.json")

    # --- A и B. три другие сети: Монте-Карло против первой поправки и против формулы изломов
    n_mc_nets = 3
    draws = 300 if STUB else 20000
    s_mc = 1e-2
    rowsA = []
    for i in range(n_mc_nets):
        p = init(np.random.default_rng(SEED + 100 + i), d, h)
        tgt = init(np.random.default_rng(SEED + 200 + i), d, h)
        Xs = np.random.default_rng(SEED + 300 + i).normal(0, 1, (64 if STUB else 256, d))
        ys = fwd(tgt, Xs)
        mc = monte_carlo(p, tgt, Xs, s_mc, draws, np.random.default_rng(SEED + 400 + i))
        f1 = float(np.mean(first_order_rows(p, Xs, s_mc)))
        k_an = float(np.mean(kink_rows(p, Xs, ys, s_mc)))
        row = {"net": i, "sigma": s_mc, "inputs": int(Xs.shape[0]), "draws": draws, "first_order": f1,
               "K_analytic": k_an, "K_analytic_over_first_order": k_an / f1}
        row.update(mc)
        row["frozen_other_over_first_order"] = mc["frozen_other"] / f1
        row["true_other_over_first_order"] = mc["true_other"] / f1
        row["frozen_other_z"] = (mc["frozen_other"] - f1) / mc["frozen_other_se"]
        row["true_minus_frozen_other_z"] = mc["true_minus_frozen_other"] / mc["true_minus_frozen_other_se"]
        row["K_analytic_over_monte_carlo"] = k_an / mc["kink"] if mc["kink"] != 0 else None
        row["K_z"] = (k_an - mc["kink"]) / mc["kink_se"]
        rowsA.append(row)
    res["A_B_other_nets_monte_carlo"] = {
        "rows": rowsA,
        "note": "Монте-Карло как в блоке N третьей проверки; kink — разность «настоящая минус замороженная» при цели "
                "«другая сеть» минус то же при цели, равной выходу сети"}
    zA = 8.0 if STUB else 4.0
    chk("A: на трёх других сетях снос сети с замороженным рисунком сходится с первой поправкой при цели «другая сеть» "
        "(sigma = 0,01; 4 ст. ошибки + 3 %)",
        all(abs(r["frozen_other"] - r["first_order"]) < zA * r["frozen_other_se"] + 0.03 * abs(r["first_order"])
            for r in rowsA),
        "если расхождение на других сетях идёт не от изломов, оно осталось бы и при замороженном рисунке активаций")
    chk("A2: проверка A не пустая: у настоящей сети отличие от замороженной при цели «другая сеть» больше 4 ст. ошибок "
        "хотя бы у двух сетей из трёх",
        STUB or sum(abs(r["true_minus_frozen_other_z"]) > 4 for r in rowsA) >= 2,
        "если у настоящих сетей расхождения нет, совпадение замороженной сети с первой поправкой ничего не говорит")
    chk("B: на трёх других сетях формула вклада изломов сходится с Монте-Карло (5 ст. ошибок или 5 %)",
        all(abs(r["K_analytic"] - r["kink"]) < max((10.0 if STUB else 5.0) * r["kink_se"], 0.05 * abs(r["kink"]))
            for r in rowsA),
        "если формула (моменты по слоям, гауссово замыкание на втором слое) подогнана под одну сеть, на других "
        "она разойдётся со счётом")

    # --- C, D, E. 20 других сетей: знак и величина K / F на большом наборе, блоки по 256 входов
    n_nets = 6 if STUB else 20
    n_big = 5120 if STUB else 204800
    blk = 256
    Xb = np.random.default_rng(SEED + 500).normal(0, 1, (n_big, d))
    rowsC = []
    for i in range(n_nets):
        p = init(np.random.default_rng(SEED + 100 + i), d, h)
        tgt = init(np.random.default_rng(SEED + 200 + i), d, h)
        yb = fwd(tgt, Xb)
        row = {"net": i}
        for s in sig:
            kr = kink_rows(p, Xb, yb, s)
            fr = first_order_rows(p, Xb, s)
            kb = kr.reshape(-1, blk).mean(1)
            fb = fr.reshape(-1, blk).mean(1)
            tag = "%g" % s
            row["first_order_" + tag] = float(fr.mean())
            row["K_" + tag] = float(kr.mean())
            row["K_over_first_order_" + tag] = float(kr.mean() / fr.mean())
            row["total_over_first_order_" + tag] = float((kr.mean() + fr.mean()) / fr.mean())
            row["share_blocks_total_opposite_to_first_order_" + tag] = float(np.mean((fb + kb) * fb < 0))
            row["share_blocks_first_order_negative_" + tag] = float(np.mean(fb < 0))
        g1, g2 = g1g2_rows(p, Xb)
        row["G1_in"], row["G2_out"] = float(g1.mean()), float(g2.mean())
        rowsC.append(row)
    r3 = np.array([r["K_over_first_order_0.001"] for r in rowsC])
    r2 = np.array([r["K_over_first_order_0.01"] for r in rowsC])
    big = np.abs(r2) > 0.1
    close = np.abs(r3[big] / r2[big] - 1) < 0.25
    op3 = np.array([r["share_blocks_total_opposite_to_first_order_0.001"] for r in rowsC])
    op2 = np.array([r["share_blocks_total_opposite_to_first_order_0.01"] for r in rowsC])
    res["C_D_E_twenty_nets"] = {
        "nets": n_nets, "inputs": n_big, "block": blk, "blocks": n_big // blk, "rows": rowsC,
        "nets_K_over_first_order_positive_0.01": int(np.sum(r2 > 0)),
        "nets_K_over_first_order_negative_0.01": int(np.sum(r2 < 0)),
        "nets_K_over_first_order_positive_0.001": int(np.sum(r3 > 0)),
        "nets_K_over_first_order_negative_0.001": int(np.sum(r3 < 0)),
        "nets_total_drift_opposite_on_many_inputs_0.01": int(np.sum(r2 < -1)),
        "nets_total_drift_opposite_on_many_inputs_0.001": int(np.sum(r3 < -1)),
        "K_over_first_order_0.01_min_median_max": [float(r2.min()), float(np.median(r2)), float(r2.max())],
        "K_over_first_order_0.001_min_median_max": [float(r3.min()), float(np.median(r3)), float(r3.max())],
        "abs_K_over_first_order_0.01_median": float(np.median(np.abs(r2))),
        "nets_with_abs_ratio_above_0.1": int(big.sum()),
        "nets_ratio_stable_between_sigmas": int(close.sum()),
        "share_blocks_opposite_0.001_min_median_max": [float(op3.min()), float(np.median(op3)), float(op3.max())],
        "share_blocks_opposite_0.01_min_median_max": [float(op2.min()), float(np.median(op2)), float(op2.max())],
        "note": "K / F — отношение вклада изломов к первой поправке на всех входах; блоки — подряд по 256 входов; "
                "у каждой сети своя цель — другая случайная сеть"}
    need = 1 if STUB else 3
    chk("C: знак вклада изломов относительно первой поправки зависит от сети: при sigma = 0,01 не меньше трёх сетей "
        "из 20 с плюсом и не меньше трёх с минусом",
        int(np.sum(r2 > 0)) >= need and int(np.sum(r2 < 0)) >= need,
        "если знак почти у всех сетей один, слова «знак зависит от сети» держались бы на двух сетях, а вклад изломов "
        "был бы систематической поправкой одного направления")
    chk("D: вклад изломов порядка sigma^2 и на других сетях: у сетей с |K / F| > 0,1 отношения при sigma = 0,001 и "
        "0,01 различаются меньше чем на четверть — не меньше чем у 80 % таких сетей",
        big.sum() > 0 and close.mean() >= (0.5 if STUB else 0.8),
        "если порядок sigma^2 в пределе многих входов — свойство одной сети, отношение менялось бы с sigma")

    res["checks"] = checks
    res["checks_can_fail_by"] = fail_modes
    res["checks_failed"] = [k for k, v in checks.items() if not v]
    res["seconds"] = round(time.time() - t_start, 1)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    for k, v in checks.items():
        print("%-4s %s" % ("да" if v else "НЕТ", k))
    print("не прошло: %d из %d; %.1f с" % (len(res["checks_failed"]), len(checks), res["seconds"]))
    return 1 if res["checks_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
