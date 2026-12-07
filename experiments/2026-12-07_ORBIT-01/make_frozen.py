#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: список замороженных файлов с суммами sha256. Пишется один раз, в коммите регистрации.

Запуск (из корня репозитория): python3 experiments/2026-12-07_ORBIT-01/make_frozen.py <frozen.json>
Проверка: python3 experiments/2026-12-07_ORBIT-01/make_frozen.py <frozen.json> --check
  — пересчитывает суммы и сравнивает с записанными; код 1 при любом расхождении или пропавшем файле.
Задания теста и разбора зовут проверку первым шагом: счёт и разбор идут только на файлах регистрации.
"""
import hashlib
import json
import os
import sys

D = "experiments/2026-12-07_ORBIT-01/"
FILES = [D + f for f in (
    "orbit_core.py", "run_orbit.py", "make_plan.py", "make_config.py",          # счёт
    "analyze_orbit.py", "pilot_summary.py", "recheck_orbit.py", "sens_params.py", "outcome_orbit.py",  # разбор (analyze_orbit читает части функциями pilot_summary)
    "parts_check.py", "sens_seed.py",                                          # сверка хешей частей; чувствительность к одному сиду
    "config_test.json", "plan_test.json", "params_test.json", "bets.json",     # решения, принятые до теста
    "jobs/run_part.sh", "jobs/test_part.sh", "jobs/test_an.sh",                # задания
    "make_frozen.py")] + [".github/workflows/neu-par.yml", "tools/raw_status.py"]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    out = sys.argv[1]
    if "--check" in sys.argv:
        want = json.load(open(out, encoding="utf-8"))["sha256"]
        bad = []
        for f in FILES:
            if f not in want:
                bad.append("нет в списке регистрации: " + f)
        for f, h in want.items():
            if not os.path.exists(f):
                bad.append("нет файла: " + f)
            elif sha(f) != h:
                bad.append("сумма не совпала: " + f)
        for b in bad:
            print("  -", b)
        print("замороженных файлов %d; расхождений %d" % (len(want), len(bad)))
        return 1 if bad else 0
    res = {"script": D + "make_frozen.py", "note": "Суммы sha256 файлов ORBIT-01 на момент регистрации.",
           "sha256": {f: sha(f) for f in FILES}}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("записано файлов:", len(FILES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
