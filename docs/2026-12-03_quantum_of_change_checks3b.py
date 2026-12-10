#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«Квант изменения», довесок к третьей расчётной проверке (КВ-1): порядок вклада изломов ReLU по sigma.

Зачем. В третьей проверке (gha_out/quant_checks3/checks3.json, блок N) не прошла одна проверка из 32: я ожидал, что
взвешенный сдвиг выхода настоящей сети S(sigma) = среднее по входам (f - y) * E[изменение выхода] растёт как
sigma^2 (показатель 1,5–2,5), а между sigma = 0,001 и 0,01 показатель вышел 1,40. Вклад изломов в снос при цели
«другая сеть» сменил знак между этими sigma. Причина изломов подтверждена там же (сеть с замороженным рисунком
активаций расхождения не даёт); здесь проверяется объяснение показателя и знака.

Объяснение (после счёта, поэтому проверяется отдельно). У одного нейрона с предактивацией z и шумом s:
E[relu(z + s n)] - relu(z) = s * psi(z / s), psi(t) = phi(t) - |t| * Phi(-|t|). Пар (вход, нейрон) с |z| < s — доля
порядка s, вклад каждой — порядка s. В пределе большого числа входов сумма растёт как s^2 (интеграл psi равен 1/2).
На конечном наборе из n входов к этому добавляется случайная часть: сумма порядка n*s слагаемых случайного знака,
каждое порядка s, — она растёт как s^1,5 / sqrt(n) и при малом s больше регулярной части.

Что считается (без Монте-Карло, моменты распространяются по слоям; на втором слое — гауссово замыкание):
  P. аналитическое S на тех же 256 входах против Монте-Карло третьей проверки при sigma = 0,001 и 0,01;
  Q. аналитический вклад изломов в снос, -2 dS/dln(lambda), против Монте-Карло (разность «настоящая минус
     замороженная» для двух целей), включая смену знака;
  R. показатель S по sigma на тех же 256 входах — воспроизводит ли аналитика наблюдённые 1,40;
  S. предел большого числа входов (200 тысяч свежих входов): показатель 1,9–2,1; отношение вклада изломов к первой
     поправке не зависит от sigma;
  T. разброс S по блокам из 256 входов растёт как sigma^1,5; доля блоков, где показатель ниже 1,5.
Сеть и входы — те же, что в трёх проверках (тот же поток случайных чисел): 8–16–16–1, ReLU.
Это расчёт формул на одной случайной необученной сети, не опыт: вердикта и предрегистрации нет.

Запуск: python3 docs/2026-12-03_quantum_of_change_checks3b.py <out.json> <checks3.json> [--stub]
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
OUT, MC = ARGS[0], ARGS[1]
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


def scaled(p, lm):
    W1, b1, W2, b2, W3, b3 = p
    return [W1 * lm, b1 * lm, W2 / lm, b2, W3, b3]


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
    """E relu(N(mu, sd^2))."""
    t = mu / sd
    return mu * ndtr(t) + sd * phi(t)


def relu_second(mu, sd):
    """E relu(N(mu, sd^2))^2."""
    t = mu / sd
    return (mu * mu + sd * sd) * ndtr(t) + mu * sd * phi(t)


def mean_shift(p, Xn, sigma):
    """E[f(theta + sigma * eps, x)] - f(theta, x) по каждому входу; шум независим во всех весах и порогах.

    Первый слой — точно (предактивация гауссова). Второй слой: среднее и дисперсия предактивации точные,
    распределение принято гауссовым (замыкание). Третий слой линеен, его шум в среднее не входит.
    """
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
    """По входам: сумма квадратов производных выхода по весам и порогам первого скрытого слоя и по весам второго."""
    W1, b1, W2, b2, W3, b3 = p
    Z1 = Xn @ W1.T + b1
    A1 = relu(Z1)
    Z2 = A1 @ W2.T + b2
    D2 = (Z2 > 0) * W3
    D1 = (D2 @ W2) * (Z1 > 0)
    return np.sum(D1 ** 2, 1) * (np.sum(Xn ** 2, 1) + 1.0), np.sum(D2 ** 2, 1) * np.sum(A1 ** 2, 1)


def g1g2(p, Xn):
    a, b = g1g2_rows(p, Xn)
    return float(np.mean(a)), float(np.mean(b))


def main():
    t_start = time.time()
    d, h = 8, 16
    rng = np.random.default_rng(SEED + 1)  # тот же поток, что в трёх проверках: сначала входы, потом сеть
    X = rng.normal(0, 1, (200 if STUB else 2000, d))
    p0 = init(rng, d, h)
    target = init(np.random.default_rng(SEED + 21), d, h)  # цель — другая случайная сеть
    Xs = X[: (64 if STUB else 256)]
    ys = fwd(target, Xs)
    hh = 0.05
    mc = json.load(open(MC, encoding="utf-8"))
    rows_mc = mc["N_kinks"]["rows"]
    res = {"script": "docs/2026-12-03_quantum_of_change_checks3b.py", "seed": SEED, "stub": STUB,
           "numpy": np.__version__, "python": sys.version.split()[0], "monte_carlo_source": MC,
           "monte_carlo_stub": mc.get("stub"), "points_small": int(Xs.shape[0])}
    chk("0: Монте-Карло взято из прогона того же размера (заглушка к заглушке, полный к полному)",
        bool(mc.get("stub")) == STUB and int(mc["net"]["points_small"]) == int(Xs.shape[0]),
        "сравнение аналитики на одних входах с Монте-Карло на других ничего не значит")

    def S_at(sigma, lm=1.0, Xn=Xs, yn=ys):
        return float(np.mean(weighted_shift(scaled(p0, lm), Xn, yn, sigma)))

    def K_at(sigma, Xn=Xs, yn=ys):
        """Вклад изломов в снос при цели «другая сеть»: -2 dS/dln(lambda), центральная разность с тем же h."""
        return -2.0 * (S_at(sigma, math.exp(hh), Xn, yn) - S_at(sigma, math.exp(-hh), Xn, yn)) / (2 * hh)

    # --- P и Q. аналитика против Монте-Карло третьей проверки на тех же входах
    rowsP = []
    for r in rows_mc:
        s = r["sigma"]
        S_an = S_at(s)
        K_an = K_at(s)
        K_mc = r["true_minus_frozen_other"] - r["true_minus_frozen_self"]
        K_se = math.hypot(r["true_minus_frozen_other_se"], r["true_minus_frozen_self_se"])
        rowsP.append({"sigma": s, "S_analytic": S_an, "S_monte_carlo": r["weighted_mean_shift_true"],
                      "S_monte_carlo_se": r["weighted_mean_shift_true_se"],
                      "S_analytic_over_monte_carlo": S_an / r["weighted_mean_shift_true"],
                      "S_z": (S_an - r["weighted_mean_shift_true"]) / r["weighted_mean_shift_true_se"],
                      "K_analytic": K_an, "K_monte_carlo": K_mc, "K_monte_carlo_se": K_se,
                      "K_analytic_over_monte_carlo": K_an / K_mc, "K_z": (K_an - K_mc) / K_se,
                      "first_order_prediction": r["prediction_first_order"],
                      "K_analytic_over_first_order": K_an / r["prediction_first_order"],
                      "K_monte_carlo_over_first_order": K_mc / r["prediction_first_order"]})
    res["P_Q_analytic_vs_monte_carlo"] = {
        "rows": rowsP, "h": hh,
        "note": "S — среднее по входам (f - y) * E[изменение выхода] в базовой точке; K — вклад изломов в снос при "
                "цели «другая сеть» (-2 dS/dln lambda); Монте-Карло для K — разность «настоящая минус замороженная» "
                "для цели «другая сеть» минус то же для цели, равной выходу сети"}
    small = [r for r in rowsP if r["sigma"] <= 1e-2]
    zP = 8.0 if STUB else 5.0
    chk("P: аналитический взвешенный сдвиг сходится с Монте-Карло при sigma = 0,001 и 0,01 (5 ст. ошибок или 3 %)",
        all(abs(r["S_analytic"] - r["S_monte_carlo"])
            < max(zP * r["S_monte_carlo_se"], 0.03 * abs(r["S_monte_carlo"])) for r in small),
        "если средний сдвиг выхода идёт не от изломов (или формула сдвига у излома неверна), суммы разойдутся")
    chk("Q: аналитический вклад изломов в снос сходится с Монте-Карло при sigma = 0,001 и 0,01 "
        "(5 ст. ошибок или 5 %)",
        all(abs(r["K_analytic"] - r["K_monte_carlo"])
            < max(zP * r["K_monte_carlo_se"], 0.05 * abs(r["K_monte_carlo"])) for r in small),
        "если расхождение сноса при цели «другая сеть» идёт не через взвешенный сдвиг выхода у изломов")
    chk("Q: знак вклада изломов в снос у аналитики тот же, что у Монте-Карло, при каждом sigma",
        STUB or all(r["K_analytic"] * r["K_monte_carlo"] > 0 for r in rowsP),
        "если смена знака между sigma = 0,001 и 0,01 — шум счёта, а не свойство набора входов, аналитика её не даст")

    # --- R. показатель по sigma на тех же входах: аналитика против наблюдённого
    def slope(a, b, sa, sb):
        return math.log(abs(b) / abs(a)) / math.log(sb / sa) if a != 0 and b != 0 else None

    ex_an = slope(rowsP[0]["S_analytic"], rowsP[1]["S_analytic"], rowsP[0]["sigma"], rowsP[1]["sigma"])
    ex_mc = slope(rowsP[0]["S_monte_carlo"], rowsP[1]["S_monte_carlo"], rowsP[0]["sigma"], rowsP[1]["sigma"])
    grid = [1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2]
    S_grid = [S_at(s) for s in grid]
    K_grid = [K_at(s) for s in grid]
    res["R_exponent_same_inputs"] = {
        "exponent_analytic_0.001_to_0.01": ex_an, "exponent_monte_carlo_0.001_to_0.01": ex_mc,
        "sigma_grid": grid, "S_analytic_on_grid": S_grid, "K_analytic_on_grid": K_grid,
        "local_exponents_S": [slope(S_grid[i], S_grid[i + 1], grid[i], grid[i + 1]) for i in range(len(grid) - 1)],
        "sign_of_K_on_grid": [int(np.sign(k)) for k in K_grid]}
    chk("R: показатель S по sigma на тех же входах у аналитики совпал с наблюдённым (±0,05)",
        ex_an is not None and ex_mc is not None and abs(ex_an - ex_mc) < (0.5 if STUB else 0.05),
        "если наблюдённый показатель ниже 2 не следует из положения изломов на этом наборе входов")

    # --- S. предел большого числа входов
    n_big = 20000 if STUB else 200000
    rngB = np.random.default_rng(SEED + 40)
    Xb = rngB.normal(0, 1, (n_big, d))
    yb = fwd(target, Xb)
    G1b, G2b = g1g2(p0, Xb)
    rowsS = []
    for s in grid:
        Sb = S_at(s, 1.0, Xb, yb)
        Kb = K_at(s, Xb, yb)
        pred = -s ** 2 * (G2b - G1b) * math.sinh(2 * hh) / hh
        rowsS.append({"sigma": s, "S": Sb, "S_over_sigma2": Sb / s ** 2, "K": Kb, "first_order_prediction": pred,
                      "K_over_first_order": Kb / pred})
    exS = [slope(rowsS[i]["S"], rowsS[i + 1]["S"], grid[i], grid[i + 1]) for i in range(len(grid) - 1)]
    i3, i2 = grid.index(1e-3), grid.index(1e-2)
    ex_big = slope(rowsS[i3]["S"], rowsS[i2]["S"], 1e-3, 1e-2)
    res["S_many_inputs"] = {"inputs": n_big, "G1_in": G1b, "G2_out": G2b, "rows": rowsS, "local_exponents_S": exS,
                            "exponent_S_0.001_to_0.01": ex_big,
                            "note": "свежие входы из того же распределения; цель — та же другая сеть"}
    chk("S: на большом наборе входов S растёт как квадрат sigma (показатель 1,9–2,1 между 0,001 и 0,01)",
        ex_big is not None and (1.7 if STUB else 1.9) < ex_big < (2.3 if STUB else 2.1),
        "если и в пределе большого числа входов показатель ниже 2, объяснение «конечный набор входов» неверно")
    chk("S: на большом наборе отношение вклада изломов к первой поправке при sigma = 0,001 и 0,01 различается "
        "меньше чем на четверть",
        abs(rowsS[i3]["K_over_first_order"] / rowsS[i2]["K_over_first_order"] - 1) < (0.6 if STUB else 0.25),
        "если вклад изломов — старшего порядка малости, отношение падало бы с sigma (в 10 раз на этом отрезке); "
        "если он растёт медленнее sigma^2 и в пределе, отношение росло бы при малом sigma")

    # --- T. разброс по блокам из 256 входов
    nblk = Xs.shape[0]
    B = n_big // nblk
    per_sigma = {}
    for s in (1e-3, 1e-2):
        w = weighted_shift(p0, Xb[: B * nblk], yb[: B * nblk], s).reshape(B, nblk).mean(1)
        per_sigma[s] = w
    m3, m2_ = per_sigma[1e-3], per_sigma[1e-2]
    sd3, sd2 = float(m3.std(ddof=1)), float(m2_.std(ddof=1))
    ok_sign = (m3 * m2_ > 0) & (m3 != 0)
    loc = np.log(np.abs(m2_[ok_sign]) / np.abs(m3[ok_sign])) / math.log(10.0)
    ex_sd = math.log(sd2 / sd3) / math.log(10.0)
    res["T_blocks"] = {"block_inputs": int(nblk), "blocks": int(B),
                       "mean_S_0.001": float(m3.mean()), "std_S_0.001": sd3, "std_over_abs_mean_0.001": sd3 / abs(float(m3.mean())),
                       "mean_S_0.01": float(m2_.mean()), "std_S_0.01": sd2, "std_over_abs_mean_0.01": sd2 / abs(float(m2_.mean())),
                       "exponent_of_std": ex_sd,
                       "share_blocks_sign_differs_between_sigmas": float(1 - ok_sign.mean()),
                       "share_blocks_exponent_below_1.5": float(np.mean(loc < 1.5) * ok_sign.mean()),
                       "share_blocks_exponent_within_1.9_2.1": float(np.mean((loc > 1.9) & (loc < 2.1)) * ok_sign.mean()),
                       "median_block_exponent": float(np.median(loc)),
                       "note": "блоки — непересекающиеся наборы по 256 входов (на заглушке по 64); показатель блока — "
                               "наклон log|S| между sigma = 0,001 и 0,01; доли — от всех блоков"}
    # разброс вклада изломов в снос (K) по тем же блокам и место исходного набора входов в этом разбросе
    Kb_rows = []
    g1r, g2r = g1g2_rows(p0, Xb[: B * nblk])
    g1blk, g2blk = g1r.reshape(B, nblk).mean(1), g2r.reshape(B, nblk).mean(1)
    for s in (1e-3, 1e-2):
        wp = weighted_shift(scaled(p0, math.exp(hh)), Xb[: B * nblk], yb[: B * nblk], s)
        wm = weighted_shift(scaled(p0, math.exp(-hh)), Xb[: B * nblk], yb[: B * nblk], s)
        kb = (-2.0 * (wp - wm) / (2 * hh)).reshape(B, nblk).mean(1)
        k_orig = K_at(s)
        pred_pop = -s ** 2 * (G2b - G1b) * math.sinh(2 * hh) / hh
        pred_blk = -s ** 2 * (g2blk - g1blk) * math.sinh(2 * hh) / hh  # первая поправка своего блока
        tot_blk = pred_blk + kb                                        # полный снос блока без членов выше sigma^2
        ratio_blk = tot_blk / pred_blk
        Kb_rows.append({"sigma": s, "K_blocks_mean": float(kb.mean()), "K_blocks_std": float(kb.std(ddof=1)),
                        "share_blocks_first_order_negative": float(np.mean(pred_blk < 0)),
                        "share_blocks_total_drift_opposite_to_first_order": float(np.mean(tot_blk * pred_blk < 0)),
                        "total_over_first_order_blocks_mean": float(ratio_blk.mean()),
                        "total_over_first_order_blocks_std": float(ratio_blk.std(ddof=1)),
                        "total_over_first_order_blocks_percentiles_5_50_95": [float(v) for v in np.percentile(ratio_blk, [5, 50, 95])],
                        "K_blocks_std_over_abs_mean": float(kb.std(ddof=1) / abs(kb.mean())),
                        "share_blocks_K_sign_opposite_to_mean": float(np.mean(kb * kb.mean() < 0)),
                        "K_original_inputs": k_orig,
                        "z_of_original_inputs": float((k_orig - kb.mean()) / kb.std(ddof=1)),
                        "share_blocks_below_original": float(np.mean(kb < k_orig)),
                        "first_order_prediction_many_inputs": pred_pop,
                        "K_blocks_mean_over_first_order": float(kb.mean() / pred_pop),
                        "K_blocks_std_over_first_order": float(kb.std(ddof=1) / abs(pred_pop))})
    res["T_blocks"]["K_rows"] = Kb_rows
    chk("T: вклад изломов в снос на исходных входах лежит в разбросе по блокам (меньше 3 ст. откл. при обоих sigma)",
        all(abs(r["z_of_original_inputs"]) < 3 for r in Kb_rows),
        "если исходный набор входов — выброс, объяснение «обычный разброс конечного набора» неверно")
    chk("T: разброс S по блокам растёт как sigma^1,5 (показатель 1,3–1,7 между 0,001 и 0,01)",
        (1.2 if STUB else 1.3) < ex_sd < (1.8 if STUB else 1.7),
        "если разброс растёт как sigma^2, как само среднее, конечный набор не объяснил бы показатель ниже 2")
    chk("T: при sigma = 0,001 разброс S по блокам больше, чем при 0,01, в долях среднего",
        sd3 / abs(float(m3.mean())) > sd2 / abs(float(m2_.mean())),
        "если относительный разброс не растёт к малым sigma, малый показатель на 256 входах — не эффект конечного набора")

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
