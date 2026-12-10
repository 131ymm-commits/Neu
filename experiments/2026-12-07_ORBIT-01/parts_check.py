#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: части теста посчитаны по плану и ядру регистрации.

Запуск (из корня репозитория):
  python3 experiments/2026-12-07_ORBIT-01/parts_check.py <frozen.json> <этап> <папки частей...>

В каждом файле части записаны суммы sha256 плана и ядра, по которым шёл счёт (run_orbit.py). Разбор сам сверяет только
то, что они одинаковы во всех частях. Здесь они сверяются с суммами регистрации из frozen.json: полный набор частей,
посчитанный по другому плану (например, с другим числом поколений) или другим ядром, разбор бы принял — номера прогонов
те же. Ещё сверяются этап и разбиение: число частей k одно во всех файлах, части 0…k−1 встречаются по одному разу.
Читаются только служебные поля файла части: plan_sha256, core_sha256, stage, part. Код 1 при любом расхождении.
"""
import glob
import json
import os
import sys

D = "experiments/2026-12-07_ORBIT-01/"


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    frozen = json.load(open(sys.argv[1], encoding="utf-8"))["sha256"]
    stage, dirs = sys.argv[2], sys.argv[3:]
    want_plan, want_core = frozen.get(D + "plan_%s.json" % stage), frozen.get(D + "orbit_core.py")
    bad, seen = [], {}
    if want_plan is None or want_core is None:
        bad.append("в списке регистрации нет плана этапа %s или ядра" % stage)
    files = []
    for d in dirs:
        found = sorted(glob.glob(os.path.join(d, "runs_part*.json")))
        if not found:
            bad.append("нет файла части в папке " + d)
        files.extend(found)
    for path in files:
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as exc:
            bad.append("не читается %s: %s" % (path, exc))
            continue
        if data.get("plan_sha256") != want_plan:
            bad.append("план не тот, что в регистрации: " + path)
        if data.get("core_sha256") != want_core:
            bad.append("ядро не то, что в регистрации: " + path)
        if data.get("stage") != stage:
            bad.append("этап %r вместо %r: %s" % (data.get("stage"), stage, path))
        part = data.get("part")
        if not (isinstance(part, list) and len(part) == 2 and all(isinstance(v, int) for v in part) and 0 <= part[0] < part[1]):
            bad.append("часть записана как %r, ожидалось [i, k]: %s" % (part, path))
        else:
            seen.setdefault(part[1], {}).setdefault(part[0], []).append(path)
    if len(seen) > 1:
        bad.append("в файлах разное число частей: %s" % sorted(seen))
    for k, by_i in sorted(seen.items()):
        for i in range(k):
            if len(by_i.get(i, [])) != 1:
                bad.append("часть %d из %d встречается %d раз" % (i, k, len(by_i.get(i, []))))
    for b in bad:
        print("  -", b)
    print("файлов частей %d, число частей по записи %s; расхождений %d" % (len(files), sorted(seen) or "нет", len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
