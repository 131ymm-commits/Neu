#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: пересчёт проверок вторым способом (другой код: numpy и scipy, свой разбор сырых файлов).

Запуск: python3 recheck_orbit.py <config.json> <params.json> <разбор analyze_orbit .json> <папка части> [...]
Сверяет ключ за ключом с выводом analyze_orbit.py: число пар, доли, несогласные пары, p (scipy.stats.binomtest),
интервалы Agresti–Min (своя запись формулы), взаимодействие (среднее, ошибка, p через scipy.stats.norm), вердикты,
тождества (V1), контроль «условия разные» (V5), доли решённых по условиям, сдвиг ρ и знаковый тест (вход ставки С12),
показатель подстройки σ (вход ставки С13), условия-близнецы (по конфигурации, без плана); параметры в разборе обязаны
совпасть с файлом параметров. Код выхода 1 при любом расхождении больше допуска или несовпадении вердикта.
Допуск: 1e-9 у точных ключей; у ключей, округлённых разбором до 6 знаков, — половина шага округления плюс 1e-9.
Не пересчитываются (описание): интервалы Уилсона, первое поколение с правдой не ниже порога, кривые по поколениям,
квартили показателя подстройки.
"""
import glob
import json
import os
import sys

import numpy as np
from scipy.stats import binomtest, norm

TOL = 1e-9
# допуск для ключей, которые разбор пишет округлёнными до 6 знаков: половина шага округления плюс запас на арифметику с
# плавающей точкой. Ровно половина шага без запаса давала ложное расхождение, когда медиана чётного числа записей ложилась
# на полшага шестого знака (сухой прогон orbit01_dry_test4 на частях пилота Б, условие diag_l4; ERRORS № 368, дополнение)
TOL_R6 = 5e-7 + TOL


def read_runs(dirs):
    runs = {}
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "runs_part*.json"))):
            with open(path, encoding="utf-8") as f:
                for r in json.load(f)["runs"]:
                    runs[(r["cond"], r["seed"])] = r
    return runs


def is_solved(r, thr):
    return bool(r["diverged_at"] is None and len(r["eval"]) > 0 and r["eval"][-1] is not None and r["eval"][-1] >= thr)


def vectors(runs, conds, thr):
    seeds = None
    for c in conds:
        s = {k[1] for k in runs if k[0] == c}
        seeds = s if seeds is None else seeds & s
    seeds = sorted(seeds)
    return seeds, [np.array([is_solved(runs[(c, s)], thr) for s in seeds], dtype=bool) for c in conds]


def label(differs, equiv):
    return {(True, True): "различие меньше интересного", (True, False): "различие", (False, True): "эквивалентно",
            (False, False): "не установлено"}[(bool(differs), bool(equiv))]


def paired(a, b, alpha, margin):
    n = int(a.size)
    n10 = int(np.sum(a & ~b))
    n01 = int(np.sum(~a & b))
    m = n10 + n01
    p = 1.0 if m == 0 else float(binomtest(n10, m, 0.5, alternative="two-sided").pvalue)
    tot = n + 2.0
    pa, pb = (n10 + 0.5) / tot, (n01 + 0.5) / tot
    center = pa - pb
    half_var = (pa + pb - center * center) / tot
    se = float(np.sqrt(max(half_var, 0.0)))
    zt = float(norm.ppf(1.0 - alpha))
    z95 = 1.959964
    return {"n": n, "share_a": float(a.mean()), "share_b": float(b.mean()), "diff": (n10 - n01) / n, "n10": n10, "n01": n01,
            "p_mcnemar_exact": p, "ci95": [center - z95 * se, center + z95 * se], "ci_tost": [center - zt * se, center + zt * se],
            "verdict": label(p < alpha, (center - zt * se > -margin) and (center + zt * se < margin))}


def inter(a1, b1, a2, b2, alpha, margin):
    w = (a1.astype(float) - b1.astype(float)) - (a2.astype(float) - b2.astype(float))
    n = int(w.size)
    d = float(w.mean())
    se = float(w.std(ddof=1) / np.sqrt(n))
    p = (1.0 if d == 0 else 0.0) if se == 0 else float(2.0 * norm.sf(abs(d) / se))
    zt = float(norm.ppf(1.0 - alpha))
    return {"n": n, "diff_of_diffs": d, "se": se, "p_normal": p, "ci95": [d - 1.959964 * se, d + 1.959964 * se],
            "ci_tost": [d - zt * se, d + zt * se], "verdict": label(p < alpha, (d - zt * se > -margin) and (d + zt * se < margin))}


def close(x, y, tol):
    if isinstance(x, (list, tuple)):
        return len(x) == len(y) and all(close(u, v, tol) for u, v in zip(x, y))
    if isinstance(x, str) or isinstance(y, str):
        return x == y
    return abs(float(x) - float(y)) <= tol


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    params = json.load(open(sys.argv[2], encoding="utf-8"))
    ref = json.load(open(sys.argv[3], encoding="utf-8"))
    runs = read_runs(sys.argv[4:])
    thr, margin = params["T"], params["margin"]
    alpha_c = params["alpha_family"] / len(params["confirmatory"])
    bad, compared = [], 0
    # параметры, с которыми шёл разбор, — те же, что у пересчёта (иначе сверка шла бы с другим порогом или уровнем)
    compared += 1
    if ref.get("params") != params:
        bad.append("параметры разбора не равны файлу параметров пересчёта")

    def cmp(group, name, mine, keys, tol_round=TOL_R6):
        nonlocal compared
        theirs = ref["checks"][group][name]
        for k in keys:
            if k == "verdict" and theirs["spec"].get("descriptive"):
                continue  # у проверки без вердикта ярлык заменён; сверяются только числа
            compared += 1
            tol = TOL if k in ("n", "n10", "n01", "p_mcnemar_exact", "p_normal", "verdict") else tol_round
            if not close(mine[k], theirs[k], tol):
                bad.append("%s/%s/%s: пересчёт %r, разбор %r" % (group, name, k, mine[k], theirs[k]))

    for c in params["confirmatory"]:
        if c["kind"] == "paired":
            _, (a, b) = vectors(runs, [c["a"], c["b"]], thr)
            cmp("confirmatory", c["name"], paired(a, b, alpha_c, margin),
                ("n", "share_a", "share_b", "diff", "n10", "n01", "p_mcnemar_exact", "ci95", "ci_tost", "verdict"))
        else:
            _, (a1, b1, a2, b2) = vectors(runs, [c["a1"], c["b1"], c["a2"], c["b2"]], thr)
            cmp("confirmatory", c["name"], inter(a1, b1, a2, b2, alpha_c, margin),
                ("n", "diff_of_diffs", "se", "p_normal", "ci95", "ci_tost", "verdict"))
    for group in ("gates", "positive", "secondary"):
        for c in params.get(group, []):
            _, (a, b) = vectors(runs, [c["a"], c["b"]], thr)
            cmp(group, c["name"], paired(a, b, c["alpha"], margin),
                ("n", "share_a", "share_b", "diff", "n10", "n01", "p_mcnemar_exact", "ci95", "ci_tost", "verdict"))
    for c in params.get("identity", []):
        seeds = sorted({k[1] for k in runs if k[0] == c["a"]} & {k[1] for k in runs if k[0] == c["b"]})
        kept = [s for s in seeds if not any(runs[(x, s)]["diverged_at"] is not None for x in (c["a"], c["b"]))]
        same = sum(1 for s in kept if runs[(c["a"], s)]["theta_sha"] == runs[(c["b"], s)]["theta_sha"]
                   and runs[(c["a"], s)]["eval"] == runs[(c["b"], s)]["eval"])
        passed = bool(kept) and same == len(kept) and len(kept) * 2 >= len(seeds)
        compared += 4
        t = ref["checks"]["identity"][c["name"]]
        if t["pairs"] != len(seeds) or t["identical"] != same or t["compared"] != len(kept) or t["ok"] != passed:
            bad.append("identity/%s: пересчёт %d из %d сверенных (пар %d, итог %s), разбор %d из %d (пар %d, итог %s)"
                       % (c["name"], same, len(kept), len(seeds), passed, t["identical"], t["compared"], t["pairs"], t["ok"]))
    # V5, «условия разные»: ни одного сида с равными записанными кривыми правды
    for c in params.get("distinct", []):
        seeds = sorted({k[1] for k in runs if k[0] == c["a"]} & {k[1] for k in runs if k[0] == c["b"]})
        same = int(sum(runs[(c["a"], s)]["eval"] == runs[(c["b"], s)]["eval"] for s in seeds))
        passed = len(seeds) > 0 and same == 0
        compared += 3
        t = ref["checks"]["distinct"].get(c["name"])
        if t is None:
            bad.append("distinct/%s: сверки нет в разборе" % c["name"])
        elif t["pairs"] != len(seeds) or t["identical"] != same or t["ok"] != passed:
            bad.append("distinct/%s: пересчёт — равных кривых %d из %d (итог %s), разбор — %d из %d (итог %s)"
                       % (c["name"], same, len(seeds), passed, t["identical"], t["pairs"], t["ok"]))
    if set(ref["checks"]["distinct"]) != {c["name"] for c in params.get("distinct", [])}:
        bad.append("distinct: список сверок разбора не равен списку параметров")
    for c in cfg["conditions"]:
        mine = [is_solved(r, thr) for k, r in runs.items() if k[0] == c["cond"]]
        t = ref["conditions"][c["cond"]]
        compared += 2
        if len(mine) != t["n"] or sum(mine) != t["solved"]:
            bad.append("условие %s: пересчёт %d из %d, разбор %d из %d" % (c["cond"], sum(mine), len(mine), t["solved"], t["n"]))
        # сдвиг баланса слоёв ρ за прогон (последняя запись минус первая) у прогонов без расходимости; знаковый тест
        dr = np.array([r["rho"][-1] - r["rho"][0] for k, r in runs.items() if k[0] == c["cond"] and r["diverged_at"] is None],
                      dtype=float)
        pos, neg = int(np.sum(dr > 0)), int(np.sum(dr < 0))
        p_sign = 1.0 if pos + neg == 0 else float(binomtest(pos, pos + neg, 0.5, alternative="two-sided").pvalue)
        st = t["drift_sign_test"]
        compared += 4
        if dr.size == 0:
            if t["drift_median"] is not None:
                bad.append("условие %s: сдвиг ρ — у пересчёта нет прогонов без расходимости, у разбора медиана %r" % (c["cond"], t["drift_median"]))
        elif t["drift_median"] is None or abs(float(np.median(dr)) - t["drift_median"]) > TOL_R6:
            bad.append("условие %s: медиана сдвига ρ — пересчёт %r, разбор %r" % (c["cond"], float(np.median(dr)), t["drift_median"]))
        if st["pos"] != pos or st["neg"] != neg or abs(st["p"] - p_sign) > TOL:
            bad.append("условие %s: знаковый тест сдвига ρ — пересчёт (%d, %d, %r), разбор (%d, %d, %r)"
                       % (c["cond"], pos, neg, p_sign, st["pos"], st["neg"], st["p"]))
    # показатель подстройки покоординатной σ: (ln-отношение σ у условия a − у условия b) / (2 ln λ), медиана по сидам
    for c in params.get("adapt", []):
        seeds = sorted({k[1] for k in runs if k[0] == c["a"]} & {k[1] for k in runs if k[0] == c["b"]})
        seeds = [s for s in seeds if runs[(c["a"], s)]["diverged_at"] is None and runs[(c["b"], s)]["diverged_at"] is None]
        t = ref["checks"]["adapt"].get(c["name"])
        compared += 3
        if not seeds:
            if t is not None:
                bad.append("adapt/%s: у пересчёта нет пар без расходимости, у разбора запись есть" % c["name"])
            continue
        lam = float(runs[(c["a"], seeds[0])]["lam"])
        idx = np.array([runs[(c["a"], s)]["sig_ratio"][-1] - runs[(c["b"], s)]["sig_ratio"][-1] for s in seeds], dtype=float)
        idx = idx / (2.0 * np.log(lam))
        between = float(np.mean((idx > 0) & (idx < 1)))
        if (t is None or t["n"] != int(idx.size) or abs(float(np.median(idx)) - t["index_median"]) > TOL_R6
                or abs(between - t["share_between_0_and_1"]) > TOL_R6):
            bad.append("adapt/%s: пересчёт — n %d, медиана %r, доля между 0 и 1 %r; разбор — %r"
                       % (c["name"], idx.size, float(np.median(idx)), between,
                          None if t is None else (t["n"], t["index_median"], t["share_between_0_and_1"])))
    # условия-близнецы: одна запись прогона у двух условий — по самой конфигурации, не через план
    def sig(c):
        extra = c.get("extra", {})
        return (c["arm"], c["act"], c["transform"], float(c.get("lam", 1.0)), tuple(sorted(extra.items())),
                float(c["hp"][0]["sigma"]), float(c["hp"][0]["alpha"]))

    single = [c for c in cfg["conditions"] if "grid" not in c and len(c.get("hp", [])) == 1]
    mine_tw = {}
    for i, a in enumerate(single):
        for b in single[i + 1:]:
            if sig(a) == sig(b):
                seeds = sorted({k[1] for k in runs if k[0] == a["cond"]} & {k[1] for k in runs if k[0] == b["cond"]})
                same = sum(1 for s in seeds if runs[(a["cond"], s)]["theta_sha"] == runs[(b["cond"], s)]["theta_sha"]
                           and runs[(a["cond"], s)]["eval"] == runs[(b["cond"], s)]["eval"])
                mine_tw[tuple(sorted((a["cond"], b["cond"])))] = [len(seeds), same]
    theirs_tw = {tuple(sorted((t["a"], t["b"]))): [t["pairs"], t["identical"]] for t in ref.get("twins", [])}
    compared += 1 + len(mine_tw)
    if mine_tw != theirs_tw:
        bad.append("близнецы: пересчёт %s, разбор %s" % (sorted(mine_tw.items()), sorted(theirs_tw.items())))
    out = {"script": "experiments/2026-12-07_ORBIT-01/recheck_orbit.py", "compared": compared, "mismatches": bad}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
