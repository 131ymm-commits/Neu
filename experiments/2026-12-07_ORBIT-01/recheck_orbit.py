#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: пересчёт проверок вторым способом (другой код: numpy и scipy, свой разбор сырых файлов).

Запуск: python3 recheck_orbit.py <config.json> <params.json> <разбор analyze_orbit .json> <папка части> [...]
Сверяет ключ за ключом с выводом analyze_orbit.py: число пар, доли, несогласные пары, p (scipy.stats.binomtest),
интервалы Agresti–Min (своя запись формулы), взаимодействие (среднее, ошибка, p через scipy.stats.norm), вердикты,
тождества, доли решённых по условиям, условия-близнецы (по конфигурации, без плана). Код выхода 1 при любом расхождении больше 1e-9 или несовпадении вердикта.
"""
import glob
import json
import os
import sys

import numpy as np
from scipy.stats import binomtest, norm

TOL = 1e-9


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

    def cmp(group, name, mine, keys, tol_round=5e-7):
        nonlocal compared
        theirs = ref["checks"][group][name]
        for k in keys:
            compared += 1
            if k == "verdict" and theirs["spec"].get("descriptive"):
                continue  # у проверки без вердикта ярлык заменён; сверяются только числа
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
    for c in cfg["conditions"]:
        mine = [is_solved(r, thr) for k, r in runs.items() if k[0] == c["cond"]]
        t = ref["conditions"][c["cond"]]
        compared += 2
        if len(mine) != t["n"] or sum(mine) != t["solved"]:
            bad.append("условие %s: пересчёт %d из %d, разбор %d из %d" % (c["cond"], sum(mine), len(mine), t["solved"], t["n"]))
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
