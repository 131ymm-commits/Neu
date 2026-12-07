#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: выбор настроек (sigma, alpha) по правилу, записанному до пилота А, и продление сетки у края.

Запуск: python3 choose_hp.py <chosen.json> <config продления .json> <сводка пилота А> [<сводка продления> ...]
Правило (journal/DECISIONS.md, 07.12.2026):
  1) у условия берётся набор с наибольшим средним итоговой правды по сидам (клетки всех сводок вместе);
  2) при точном равенстве — меньшая sigma, затем меньший alpha;
  3) если лучший набор на краю общей сетки — сетка продлевается на шаг в эту сторону (ряд или столбец целиком);
     не больше двух продлений на условие; после двух берётся лучший из посчитанных с пометкой «на краю».
Шаг продления: sigma — вдвое; alpha — по лестнице 1–3–10.
Файл продления пишется, только если оно нужно хотя бы одному условию; иначе в chosen.json стоит extension_needed = false.
Имя этапа продления — "<приставка><номер круга>"; приставка — переменная окружения ORBIT_STAGE_PREFIX (по умолчанию
"pilotA", как в первом пилоте А). На выбор настроек приставка не влияет.
"""
import json
import math
import os
import sys

MAX_EXT = 2


def step_sigma(x, up):
    return float("%.6g" % (x * 2.0 if up else x / 2.0))


def step_alpha(x, up):
    e = math.floor(math.log10(x) + 1e-9)
    m = round(x / 10 ** e)
    if m not in (1, 3):
        raise ValueError("alpha не на лестнице 1–3–10: %r" % x)
    if up:
        return float("%.6g" % (3 * 10 ** e if m == 1 else 10 ** (e + 1)))
    return float("%.6g" % (3 * 10 ** (e - 1) if m == 1 else 10 ** e))


def main():
    out_path, ext_path, paths = sys.argv[1], sys.argv[2], sys.argv[3:]
    sums = [json.load(open(p, encoding="utf-8")) for p in paths]
    first = sums[0]
    chosen, ext_conditions = {}, []
    for cond, e0 in first["conditions"].items():
        cells = {}
        rounds = 0
        for k, s in enumerate(sums):
            if cond not in s["conditions"]:
                continue
            if k > 0:
                rounds += 1
            if s["seeds"] != first["seeds"] or s["common"] != first["common"]:
                raise ValueError("сводки посчитаны на разных сидах или настройках: " + cond)
            for c in s["conditions"][cond]["cells"]:
                key = (c["sigma"], c["alpha"])
                if key in cells:
                    raise ValueError("клетка посчитана дважды: %s %s" % (cond, c["tag"]))
                cells[key] = c
        sigmas = sorted({k[0] for k in cells})
        alphas = sorted({k[1] for k in cells})
        if len(cells) != len(sigmas) * len(alphas):
            raise ValueError("общая сетка не прямоугольная: " + cond)
        order = sorted(cells.values(), key=lambda x: (-x["mean_final"], x["sigma"], x["alpha"]))
        best = order[0]
        edge = []
        new_s, new_a = [], []
        if best["sigma"] == sigmas[0]:
            edge.append("sigma: нижний край")
            new_s.append(step_sigma(sigmas[0], False))
        if best["sigma"] == sigmas[-1]:
            edge.append("sigma: верхний край")
            new_s.append(step_sigma(sigmas[-1], True))
        if best["alpha"] == alphas[0]:
            edge.append("alpha: нижний край")
            new_a.append(step_alpha(alphas[0], False))
        if best["alpha"] == alphas[-1]:
            edge.append("alpha: верхний край")
            new_a.append(step_alpha(alphas[-1], True))
        need = bool(edge) and rounds < MAX_EXT
        chosen[cond] = {"sigma": best["sigma"], "alpha": best["alpha"], "tag": best["tag"], "mean_final": best["mean_final"],
                        "median_final": best["median_final"], "diverged": best["diverged"], "n": best["n"],
                        "second": {"tag": order[1]["tag"], "mean_final": order[1]["mean_final"]} if len(order) > 1 else None,
                        "sigma_grid": sigmas, "alpha_grid": alphas, "cells": len(cells), "on_edge": edge,
                        "extensions_done": rounds, "extension_needed": need,
                        "arm": e0["arm"], "act": e0["act"], "transform": e0["transform"], "lam": e0["lam"]}
        if cond == "iso_l1":
            # заведомо плохие настройки для положительного контроля чувствительности (правило — RULES_BEFORE_DATA.md, §5):
            # клетка без расходившихся прогонов со средним, ближайшим к середине между лучшим и худшим средним таких клеток
            clean = [c for c in cells.values() if c["diverged"] == 0]
            if clean:
                hi = max(c["mean_final"] for c in clean)
                lo = min(c["mean_final"] for c in clean)
                mid = 0.5 * (hi + lo)
                bad = sorted(clean, key=lambda x: (abs(x["mean_final"] - mid), x["sigma"], x["alpha"]))[0]
                chosen[cond]["bad_cell"] = {"sigma": bad["sigma"], "alpha": bad["alpha"], "tag": bad["tag"],
                                            "mean_final": bad["mean_final"], "midpoint": round(mid, 4),
                                            "best_mean": hi, "worst_mean": lo, "clean_cells": len(clean)}
        if need:
            # новые клетки: новые ряды sigma по всем alpha (старым и новым) и новые столбцы alpha по старым sigma
            hp = []
            for s in new_s:
                for a in alphas + new_a:
                    hp.append({"tag": "s%g_a%g" % (s, a), "sigma": s, "alpha": a})
            for a in new_a:
                for s in sigmas:
                    hp.append({"tag": "s%g_a%g" % (s, a), "sigma": s, "alpha": a})
            ext_conditions.append({"cond": cond, "arm": e0["arm"], "act": e0["act"], "transform": e0["transform"],
                                   "lam": e0["lam"], "hp": sorted(hp, key=lambda x: (x["sigma"], x["alpha"]))})
    res = {"script": "experiments/2026-12-07_ORBIT-01/choose_hp.py", "inputs": len(paths), "seeds": first["seeds"],
           "common": first["common"], "extension_needed": bool(ext_conditions), "chosen": chosen}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
    if ext_conditions:
        stage = "%s%d" % (os.environ.get("ORBIT_STAGE_PREFIX", "pilotA"), len(paths) + 1)
        cfg = {"stage": stage, "note": "Продление сетки у края по правилу, записанному до пилота А (journal/DECISIONS.md, 07.12.2026).",
               "common": first["common"], "seeds": first["seeds"], "conditions": ext_conditions}
        with open(ext_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    for cond, c in chosen.items():
        print("%-12s sigma %-7g alpha %-7g среднее %9.1f  край: %s%s" % (
            cond, c["sigma"], c["alpha"], c["mean_final"], "; ".join(c["on_edge"]) or "нет",
            "  -> продление" if c["extension_needed"] else ""))
    print("продление нужно:", bool(ext_conditions), "; новых клеток:", sum(len(c["hp"]) for c in ext_conditions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
