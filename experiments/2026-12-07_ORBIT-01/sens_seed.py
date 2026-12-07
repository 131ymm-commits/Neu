#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: чувствительность проверок к одному сиду — описание, не вердикт.

Запуск (из папки опыта):
  python3 sens_seed.py <config.json> <params.json> <сид> <test.json> <out.json> <папки частей...>

Убирает один сид из всех условий и повторяет те же проверки той же функцией, что разбор (analyze_orbit.run_checks).
Пишет ярлыки, разности и числа несогласных пар без этого сида рядом с числами полного разбора (test.json).
Зачем: сид 100000 считался заглушкой до регистрации (ERRORS № 367, правка совета 88). Вердикты опыта выносит разбор
на всех сидах; этот файл показывает, держатся ли ярлыки без одного сида.

Замки: вход читается теми же функциями, что разбор (неполный вход — код 1); сид, которого нет в прогонах, — код 1;
пересчёт на всех сидах обязан совпасть с test.json по ярлыкам, числу пар и несогласным парам — иначе код 1
(значит, вход или параметры не те, что у разбора).
"""
import json
import sys

import make_plan
from analyze_orbit import by_cond, run_checks
from pilot_summary import load_runs

GROUPS = ("confirmatory", "gates", "positive", "secondary")
KEYS = ("verdict", "n", "n10", "n01", "diff", "diff_of_diffs", "p_mcnemar_exact", "p_normal", "share_a", "share_b")


def brief(r):
    return {k: r[k] for k in KEYS if k in r}


def main():
    if len(sys.argv) < 7:
        print(__doc__)
        return 2
    cfg_path, params_path, seed, test_path, out_path, dirs = (sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4],
                                                              sys.argv[5], sys.argv[6:])
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    params = json.load(open(params_path, encoding="utf-8"))
    test = json.load(open(test_path, encoding="utf-8"))
    plan = make_plan.build(cfg)
    runs, info, problems = load_runs(dirs, plan)
    if problems:
        print("вход неполон или с ошибкой, чувствительность не пишется:")
        for p in problems[:20]:
            print("  -", p)
        return 1
    table = by_cond(runs)
    full, alpha_c = run_checks(table, params)
    # замок: пересчёт на всех сидах совпадает с разбором
    bad = []
    for g in GROUPS:
        for name, r in full[g].items():
            t = test["checks"][g].get(name)
            if t is None or any(t.get(k) != r.get(k) for k in ("verdict", "n", "n10", "n01")):
                bad.append("%s/%s" % (g, name))
    if bad or test["params"].get("T") != params.get("T"):
        print("пересчёт на всех сидах не совпал с test.json:", ", ".join(bad) or "порог T")
        return 1
    with_seed = sorted(c for c in table if seed in table[c])
    if not with_seed:
        print("сида %d нет в прогонах: убирать нечего" % seed)
        return 1
    for c in with_seed:
        del table[c][seed]
    part, _ = run_checks(table, params)
    out = {"script": "experiments/2026-12-07_ORBIT-01/sens_seed.py", "stage": cfg["stage"], "dropped_seed": seed,
           "conditions_with_seed": len(with_seed), "T": params["T"], "alpha_per_confirmatory": alpha_c,
           "note": "описание: вердикты выносит разбор на всех сидах (test.json)"}
    changed = []
    for g in GROUPS:
        out[g] = {}
        for name in full[g]:
            a, b = brief(full[g][name]), brief(part[g][name])
            same = a.get("verdict") == b.get("verdict")
            out[g][name] = {"all_seeds": a, "without_seed": b, "same_verdict": same}
            if not same:
                changed.append(name)
    out["verdict_changed"] = changed
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("без сида %d: условий с этим сидом %d; ярлык сменился у %d проверок%s" % (
        seed, len(with_seed), len(changed), (": " + ", ".join(changed)) if changed else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
