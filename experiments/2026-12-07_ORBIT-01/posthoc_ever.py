#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01, ПОСТ-ХОК (после данных теста; вердиктов опыта не меняет): те же проверки по мере «хоть раз».

Запуск (из папки опыта):
  python3 posthoc_ever.py <config.json> <params.json> <test.json> <out.json> <папки частей...>

Повод (находка независимой проверки отчёта, 08.12.2026). Мера регистрации — «решено»: итог прогона, то есть правда
весов после последнего поколения, не ниже T (PREREG §2). В записях реестра мера названа «доля прогонов, дошедших до T
за 250 поколений» (PREREG §6): эти слова читаются и как «хоть раз был не ниже T». Меры разные: прогон, который был не
ниже T на одной из записей и закончил ниже, по мере регистрации не засчитан.
Что считает: для каждой парной проверки и каждой разности разностей из params.json — то же самое той же функцией
(analyze_orbit.paired_contrast, analyze_orbit.interaction; уровень и порог интересного те же) по двум признакам прогона:
  «итог»     — analyze_orbit.solved: правда после последнего поколения не ниже T (мера регистрации);
  «хоть раз» — analyze_orbit.first_hit не None: правда не ниже T хотя бы на одном записанном поколении.
Записи идут с шагом, заданным в config.json (в тесте — поколения 0, 50, …, 250): «хоть раз» — по записям, а не по всем
поколениям. Последняя запись и есть итог, поэтому «итог» влечёт «хоть раз» (у расходившегося прогона итога нет).

Замки:
  - вход читается теми же функциями, что разбор (неполный вход — код 1);
  - самопроверка с известным ответом: по признаку «итог» каждый ключ каждой проверки обязан совпасть с test.json
    (разбор регистрации); доли «итог» и «хоть раз» по условиям обязаны совпасть с test.json (solved, ever_solved_share).
    Любое расхождение — код 1, файл вывода не пишется;
  - у проверок, ушедших в описание по правилу мощности (K7, K8), ярлык не ставится и здесь.
Вердикты опыта выносит разбор регистрации (test.json, outcome.json). Этот файл — описание чувствительности к чтению меры.
"""
import json
import sys

import make_plan
from analyze_orbit import by_cond, common_seeds, first_hit, interaction, paired_contrast, solved
from pilot_summary import load_runs

GROUPS = ("confirmatory", "gates", "positive", "secondary")
DESCRIPTIVE = "описание (по правилу мощности вердикта нет)"
BRIEF = ("verdict", "n", "n10", "n01", "diff", "diff_of_diffs", "p_mcnemar_exact", "p_normal", "ci95", "ci_tost",
         "share_a", "share_b", "differs", "equivalent")


def brief(r):
    return {k: r[k] for k in BRIEF if k in r}


def main():
    if len(sys.argv) < 6:
        print(__doc__)
        return 2
    cfg_path, params_path, test_path, out_path, dirs = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    params = json.load(open(params_path, encoding="utf-8"))
    test = json.load(open(test_path, encoding="utf-8"))
    plan = make_plan.build(cfg)
    runs, info, problems = load_runs(dirs, plan)
    if problems:
        print("вход неполон или с ошибкой, пост-хок не пишется:")
        for p in problems[:20]:
            print("  -", p)
        return 1
    table = by_cond(runs)
    thr, margin = params["T"], params["margin"]
    n_conf = len(params.get("confirmatory", []))
    alpha_c = params["alpha_family"] / n_conf if n_conf else None

    def final(cond, seeds):
        return [solved(table[cond][s], thr) for s in seeds]

    def ever(cond, seeds):
        return [1 if first_hit(table[cond][s], thr) is not None else 0 for s in seeds]

    bad = []
    if test["params"].get("T") != thr:
        bad.append("порог T в test.json (%s) не равен порогу params (%s)" % (test["params"].get("T"), thr))
    if test.get("alpha_per_confirmatory") != alpha_c:
        bad.append("уровень проверки в test.json не равен уровню params")
    compared = 0
    out_checks = {}
    changed = []
    for g in GROUPS:
        out_checks[g] = {}
        for c in params.get(g, []):
            name = c["name"]
            alpha = alpha_c if g == "confirmatory" else c["alpha"]
            res = {}
            for label, ind in (("final", final), ("ever", ever)):
                if g == "confirmatory" and c["kind"] != "paired":
                    seeds = common_seeds(table, [c["a1"], c["b1"], c["a2"], c["b2"]])
                    r = interaction(ind(c["a1"], seeds), ind(c["b1"], seeds), ind(c["a2"], seeds), ind(c["b2"], seeds), alpha, margin)
                else:
                    seeds = common_seeds(table, [c["a"], c["b"]])
                    r = paired_contrast(ind(c["a"], seeds), ind(c["b"], seeds), alpha, margin)
                if c.get("descriptive"):
                    r["verdict"] = DESCRIPTIVE
                res[label] = r
            # самопроверка: по признаку «итог» — те же числа, что в разборе регистрации
            ref = (test["checks"].get(g) or {}).get(name)
            if ref is None:
                bad.append("%s/%s: проверки нет в test.json" % (g, name))
            else:
                for k, v in res["final"].items():
                    compared += 1
                    if ref.get(k) != v:
                        bad.append("%s/%s, ключ %s: здесь %r, в test.json %r" % (g, name, k, v, ref.get(k)))
            same = res["final"]["verdict"] == res["ever"]["verdict"]
            out_checks[g][name] = {"spec": c, "final": brief(res["final"]), "ever": brief(res["ever"]), "same_verdict": same}
            if not same:
                changed.append(name)
    conds = {}
    for c in cfg["conditions"]:
        cond = c["cond"]
        seeds = sorted(table[cond])
        f, e = sum(final(cond, seeds)), sum(ever(cond, seeds))
        conds[cond] = {"n": len(seeds), "final": f, "ever": e, "ever_not_final": e - f,
                       "final_share": round(f / len(seeds), 6), "ever_share": round(e / len(seeds), 6)}
        ref = test["conditions"].get(cond)
        compared += 2
        if ref is None or ref.get("solved") != f or ref.get("ever_solved_share") != conds[cond]["ever_share"]:
            bad.append("условие %s: итог %d и доля «хоть раз» %s не совпали с test.json" % (cond, f, conds[cond]["ever_share"]))
        if e < f:
            bad.append("условие %s: «хоть раз» меньше «итога» — признаки посчитаны неверно" % cond)
    if bad:
        print("самопроверка не сошлась с test.json (%d расхождений), пост-хок не пишется:" % len(bad))
        for p in bad[:30]:
            print("  -", p)
        return 1
    g0 = runs[next(iter(runs))]["g"]
    out = {"script": "experiments/2026-12-07_ORBIT-01/posthoc_ever.py", "stage": cfg["stage"],
           "note": "ПОСТ-ХОК, после данных теста: чувствительность к чтению меры; вердикты опыта выносит разбор регистрации",
           "measure_final": "итог: правда весов после последнего поколения не ниже T (мера регистрации, analyze_orbit.solved)",
           "measure_ever": "хоть раз: правда не ниже T хотя бы на одном записанном поколении (analyze_orbit.first_hit)",
           "recorded_generations": g0, "T": thr, "margin": margin, "alpha_per_confirmatory": alpha_c,
           "input": info, "self_check": {"compared": compared, "mismatches": []},
           "checks": out_checks, "conditions": conds, "verdict_changed": changed}
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("пост-хок «хоть раз»: проверок %d, сверено ключей с test.json %d, расхождений 0; ярлык функции другой у: %s -> %s" % (
        sum(len(v) for v in out_checks.values()), compared, ", ".join(changed) or "ни у одной", out_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
