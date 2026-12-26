#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: параметры разбора из основы и вывода заданий.

Запуск: python3 make_params.py <params_base.json> <threshold.json> <power.json или -> <params.json>
Порог T — из threshold.json (правило наибольшего разрыва на пилоте Б). Если дан power.json: проверки взаимодействия
помечаются descriptive, когда их мощность ниже порога правила (power.json: interaction_gets_verdict), и записывается
число сидов по правилу мощности. Руками числа не переносятся.
"""
import json
import sys


def main():
    base = json.load(open(sys.argv[1], encoding="utf-8"))
    thr = json.load(open(sys.argv[2], encoding="utf-8"))
    if thr.get("T") is None:
        print("порога нет:", thr.get("detail"))
        return 1
    base["T"] = thr["T"]
    base["T_source"] = {"rule": thr["rule"], "detail": thr["detail"], "stage": thr["stage"]}
    if sys.argv[3] != "-":
        pw = json.load(open(sys.argv[3], encoding="utf-8"))
        if pw.get("checks_failed"):
            print("в расчёте мощности не прошли проверки:", pw["checks_failed"])
            return 1
        if pw.get("n_chosen") is None:
            print("правило мощности не дало числа сидов")
            return 1
        base["n_seeds"] = pw["n_chosen"]
        if pw.get("stub"):
            base["power_stub"] = True  # счёт на заглушке: такие параметры в регистрацию не идут
        base["power_source"] = {"alpha_per_test": pw["alpha_per_test"], "min_power_by_n_r0": pw["min_power_by_n_r0"],
                                "interaction_min_power_at_n_r0": pw["interaction_min_power_at_n_r0"],
                                "interaction_gets_verdict": pw["interaction_gets_verdict"], "r_pilot": pw["r_pilot"]}
        for c in base["confirmatory"]:
            if c["kind"] == "interaction" and not pw["interaction_gets_verdict"]:
                c["descriptive"] = True
    with open(sys.argv[4], "w", encoding="utf-8") as f:
        json.dump(base, f, ensure_ascii=False, indent=1)
    print("параметры: T = %g%s" % (base["T"], "" if "n_seeds" not in base else "; число сидов %d" % base["n_seeds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
