#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: разбор пилота А (подбор sigma и alpha) по заранее записанному правилу.

Запуск: python3 pilot_summary.py <config.json> <out.json> <out.md> <папка части> [<папка части> ...]
Правило выбора (journal/DECISIONS.md, запись 07.12.2026 о пилоте А, записано до запуска):
  1) для условия берётся набор (sigma, alpha) с наибольшим средним по сидам итоговой правды (последнее поколение);
     расходившийся прогон получает DIVERGED_SCORE (нижняя граница награды);
  2) при точном равенстве — меньшая sigma, затем меньший alpha;
  3) если лучший набор на краю сетки, это помечается (край -> продление сетки отдельным заданием).
Скрипт ничего не выбирает сверх правила: порог «решено» и мощность по пилоту А не выводятся.
Вход проверяется: у каждой части error пуст, хеши плана и ядра одни, прогоны покрывают план без пропусков и повторов.
Код выхода 1, если вход неполон или с ошибкой (сводка тогда не пишется).
"""
import glob
import json
import math
import os
import sys

import make_plan

DIVERGED_SCORE = -3255.0


def mean(xs):
    return sum(xs) / len(xs)


def sd(xs):
    if len(xs) < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def median(xs):
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])


def final_score(run):
    """Итоговая правда прогона; расходившийся прогон — нижняя граница."""
    if run["diverged_at"] is not None or not run["eval"] or run["eval"][-1] is None:
        return DIVERGED_SCORE
    return run["eval"][-1]


def load_runs(dirs, plan):
    """Собрать прогоны из папок частей и сверить с планом. Возвращает (прогоны по номеру, сведения о входе, ошибки)."""
    problems = []
    files = []
    for d in dirs:
        found = sorted(glob.glob(os.path.join(d, "runs_part*.json")))
        if not found:
            problems.append("нет файла части в папке " + d)
        files.extend(found)
    runs = {}
    plan_shas, core_shas, commits = set(), set(), set()
    for path in files:
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as exc:  # битый файл — вход неполон
            problems.append("не читается %s: %s" % (path, exc))
            continue
        if data.get("error") is not None:
            problems.append("поле error в %s: %s" % (path, data["error"]))
        plan_shas.add(data.get("plan_sha256"))
        core_shas.add(data.get("core_sha256"))
        commits.add(data.get("commit"))
        for r in data.get("runs", []):
            if "run_error" in r:
                problems.append("прогон с ошибкой в %s: %s" % (path, r.get("id")))
                continue
            if r["id"] in runs:
                problems.append("повтор прогона " + r["id"])
            runs[r["id"]] = r
    want = [r["id"] for r in plan["runs"]]
    missing = [i for i in want if i not in runs]
    extra = [i for i in runs if i not in set(want)]
    if missing:
        problems.append("нет прогонов плана: %d из %d (первый: %s)" % (len(missing), len(want), missing[0]))
    if extra:
        problems.append("прогоны вне плана: %d (первый: %s)" % (len(extra), extra[0]))
    if len(plan_shas) > 1:
        problems.append("разные хеши плана в частях: %s" % sorted(str(s) for s in plan_shas))
    if len(core_shas) > 1:
        problems.append("разные хеши ядра в частях: %s" % sorted(str(s) for s in core_shas))
    info = {"files": len(files), "runs": len(runs), "runs_planned": len(want),
            "plan_sha256": sorted(str(s) for s in plan_shas), "core_sha256": sorted(str(s) for s in core_shas),
            "commits": sorted(str(s) for s in commits)}
    return runs, info, problems


def curve(rs, key):
    """Среднее по сидам на каждом записанном поколении (только нерасходившиеся прогоны с полной записью)."""
    full = [r for r in rs if r["diverged_at"] is None]
    if not full:
        return {"g": [], "mean": [], "n": 0}
    g = full[0]["g"]
    full = [r for r in full if r["g"] == g and key in r]
    cols = []
    for j in range(len(g)):
        vals = [r[key][j] for r in full if r[key][j] is not None]
        cols.append(round(mean(vals), 4) if vals else None)
    return {"g": g, "mean": cols, "n": len(full)}


def summarize(cfg, runs):
    out = {}
    for c in cfg["conditions"]:
        cond = c["cond"]
        if "grid" in c:
            sigmas, alphas = list(c["grid"]["sigma"]), list(c["grid"]["alpha"])
            hps = [(make_plan.tag_of(s, a), s, a) for s in sigmas for a in alphas]
        else:  # продление сетки: список клеток, не обязательно прямоугольник
            hps = [(h["tag"], h["sigma"], h["alpha"]) for h in c["hp"]]
            sigmas, alphas = sorted({h[1] for h in hps}), sorted({h[2] for h in hps})
        rect = len(hps) == len(sigmas) * len(alphas)
        cells = []
        for tag, s, a in hps:
            rs = sorted((r for r in runs.values() if r["cond"] == cond and r["hp"] == tag), key=lambda r: r["seed"])
            sc = [final_score(r) for r in rs]
            cells.append({"tag": tag, "sigma": s, "alpha": a, "n": len(rs),
                          "mean_final": round(mean(sc), 4), "sd_final": None if sd(sc) is None else round(sd(sc), 4),
                          "median_final": round(median(sc), 4), "min_final": round(min(sc), 4),
                          "max_final": round(max(sc), 4),
                          "diverged": sum(1 for r in rs if r["diverged_at"] is not None),
                          "finals_by_seed": [round(v, 4) for v in sc]})
        # правило: наибольшее среднее; при точном равенстве — меньшая sigma, затем меньший alpha
        best = sorted(cells, key=lambda x: (-x["mean_final"], x["sigma"], x["alpha"]))[0]
        edge = []
        if not rect:
            edge.append("клетки продления: край общей сетки считает choose_hp.py")
        else:
            if best["sigma"] == min(sigmas):
                edge.append("sigma: нижний край")
            if best["sigma"] == max(sigmas):
                edge.append("sigma: верхний край")
            if best["alpha"] == min(alphas):
                edge.append("alpha: нижний край")
            if best["alpha"] == max(alphas):
                edge.append("alpha: верхний край")
        second = sorted(cells, key=lambda x: (-x["mean_final"], x["sigma"], x["alpha"]))[1] if len(cells) > 1 else None
        rs_best = [r for r in runs.values() if r["cond"] == cond and r["hp"] == best["tag"]]
        entry = {"arm": c["arm"], "act": c["act"], "transform": c["transform"], "lam": c.get("lam", 1.0),
                 "sigma_grid": sigmas, "alpha_grid": alphas, "rectangular": rect, "cells": cells,
                 "best": {k: best[k] for k in ("tag", "sigma", "alpha", "mean_final", "sd_final", "median_final",
                                                 "min_final", "max_final", "diverged", "n")},
                 "best_on_edge": edge,
                 "second": None if second is None else {k: second[k] for k in ("tag", "sigma", "alpha", "mean_final")},
                 "best_curves": {"eval": curve(rs_best, "eval"), "train": curve(rs_best, "train"),
                                 "rho": curve(rs_best, "rho"), "ln_norm": curve(rs_best, "ln_norm")}}
        if c["arm"] == "diag":
            entry["best_curves"]["sig_ratio"] = curve(rs_best, "sig_ratio")
        out[cond] = entry
    return out


def cross(summary):
    """Сверка с ожиданиями, записанными до пилота: перенос настроек iso из точки 1 в точки 1/4 и 4; настройка заново."""
    res = {}
    if "iso_l1" not in summary:
        return res
    b1 = summary["iso_l1"]["best"]
    for cond in ("iso_l0.25", "iso_l4"):
        if cond not in summary:
            continue
        same = [x for x in summary[cond]["cells"] if x["tag"] == b1["tag"]]
        own = summary[cond]["best"]
        res[cond] = {"hp_from_l1": b1["tag"],
                     "mean_final_with_hp_from_l1": same[0]["mean_final"] if same else None,
                     "diff_vs_l1_same_hp": round(same[0]["mean_final"] - b1["mean_final"], 4) if same else None,
                     "own_best": own["tag"], "own_best_mean_final": own["mean_final"],
                     "diff_own_best_vs_l1_best": round(own["mean_final"] - b1["mean_final"], 4)}
    return res


def table_md(cond, e):
    lines = ["### %s (%s, %s, λ = %g)" % (cond, e["arm"], e["act"], e["lam"]), "",
             "Среднее итоговой правды по сидам (в скобках — число расходившихся прогонов, если есть).", "",
             "| σ \\ α | " + " | ".join("%g" % a for a in e["alpha_grid"]) + " |",
             "|---|" + "---|" * len(e["alpha_grid"])]
    by = {(x["sigma"], x["alpha"]): x for x in e["cells"]}
    for s in e["sigma_grid"]:
        row = []
        for a in e["alpha_grid"]:
            if (s, a) not in by:  # клетки продления покрывают сетку не целиком
                row.append("·")
                continue
            x = by[(s, a)]
            cell = "%.0f" % x["mean_final"]
            if x["diverged"]:
                cell += " (%d)" % x["diverged"]
            if x["tag"] == e["best"]["tag"]:
                cell = "**" + cell + "**"
            row.append(cell)
        lines.append("| %g | " % s + " | ".join(row) + " |")
    b = e["best"]
    lines += ["", "Выбор по правилу: σ = %g, α = %g; среднее %.1f, ст. откл. %s, медиана %.1f, от %.1f до %.1f; расходившихся %d из %d."
              % (b["sigma"], b["alpha"], b["mean_final"], "нет" if b["sd_final"] is None else "%.1f" % b["sd_final"],
                 b["median_final"], b["min_final"], b["max_final"], b["diverged"], b["n"]),
              "Край сетки: " + ("; ".join(e["best_on_edge"]) if e["best_on_edge"] else "нет") + ".",
              "Второй по среднему: %s (%.1f)." % (e["second"]["tag"], e["second"]["mean_final"]) if e["second"] else "", ""]
    cv = e["best_curves"]["eval"]
    if cv["g"]:
        step = max(1, len(cv["g"]) // 10)
        idx = list(range(0, len(cv["g"]), step))
        if idx[-1] != len(cv["g"]) - 1:
            idx.append(len(cv["g"]) - 1)
        rho = e["best_curves"]["rho"]["mean"]
        lines += ["Ход у выбранного набора (среднее по %d нерасходившимся прогонам):" % cv["n"], "",
                  "| поколение | " + " | ".join(str(cv["g"][j]) for j in idx) + " |",
                  "|---|" + "---|" * len(idx),
                  "| правда | " + " | ".join("%.0f" % cv["mean"][j] for j in idx) + " |",
                  "| баланс слоёв ρ | " + " | ".join("%.3f" % rho[j] for j in idx) + " |"]
        if "sig_ratio" in e["best_curves"]:
            sr = e["best_curves"]["sig_ratio"]["mean"]
            lines.append("| ln σ̄(вход) − ln σ̄(выход) | " + " | ".join("%.3f" % sr[j] for j in idx) + " |")
        lines.append("")
    return lines


def main():
    if len(sys.argv) < 5:
        print(__doc__)
        return 2
    cfg_path, out_json, out_md, dirs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    plan = make_plan.build(cfg)
    runs, info, problems = load_runs(dirs, plan)
    if problems:
        print("вход неполон или с ошибкой, сводка не пишется:")
        for p in problems[:20]:
            print("  -", p)
        return 1
    summary = summarize(cfg, runs)
    res = {"script": "experiments/2026-12-07_ORBIT-01/pilot_summary.py", "stage": cfg["stage"], "input": info,
           "rule": "наибольшее среднее итоговой правды по сидам; расходившийся прогон = %g; при равенстве — меньшая sigma, "
                   "затем меньший alpha; край сетки помечается" % DIVERGED_SCORE,
           "common": cfg["common"], "seeds": cfg["seeds"], "conditions": summary, "cross": cross(summary)}
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
    md = ["# ORBIT-01, пилот А: подбор настроек (сводка по правилу, записанному до запуска)", "",
          "Сгенерировано `pilot_summary.py` из вывода частей; руками не правится. Сиды %d–%d, поколений %d, пар %d, эпизодов %d."
          % (cfg["seeds"][0], cfg["seeds"][0] + cfg["seeds"][1] - 1, cfg["common"]["generations"], cfg["common"]["pairs"],
             cfg["common"]["episodes"]),
          "Прогонов %d из %d по плану; файлов частей %d." % (info["runs"], info["runs_planned"], info["files"]), "",
          "| условие | σ | α | среднее | медиана | край сетки |", "|---|---|---|---|---|---|"]
    for cond, e in summary.items():
        b = e["best"]
        md.append("| %s | %g | %g | %.1f | %.1f | %s |" % (cond, b["sigma"], b["alpha"], b["mean_final"], b["median_final"],
                                                         "; ".join(e["best_on_edge"]) if e["best_on_edge"] else "нет"))
    md.append("")
    cr = res["cross"]
    if cr:
        md += ["## Перенос настроек `iso` из точки λ = 1 и настройка заново", "",
               "| точка | настройки из λ = 1 | среднее с ними | разность с λ = 1 | свои лучшие | их среднее | разность с лучшим при λ = 1 |",
               "|---|---|---|---|---|---|---|"]
        for cond, x in cr.items():
            md.append("| %s | %s | %.1f | %+.1f | %s | %.1f | %+.1f |" % (
                cond, x["hp_from_l1"], x["mean_final_with_hp_from_l1"], x["diff_vs_l1_same_hp"], x["own_best"],
                x["own_best_mean_final"], x["diff_own_best_vs_l1_best"]))
        md.append("")
    md.append("## Сетки по условиям")
    md.append("")
    for cond, e in summary.items():
        md += table_md(cond, e)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("сводка: условий %d, прогонов %d -> %s, %s" % (len(summary), info["runs"], out_json, out_md))
    for cond, e in summary.items():
        print("  %-12s лучший %-16s край: %s" % (cond, e["best"]["tag"], "; ".join(e["best_on_edge"]) or "нет"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
