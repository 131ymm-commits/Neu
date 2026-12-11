#!/usr/bin/env python3
"""ТЕНЗОР-01: проверка принятых клеток теста дополненным списком запрещённого (совет 92, решение (в)).
Находки постройки (леммы вне списков, закрывающие строку одним шагом; DEVIATIONS.md) — в deviations_forbidden.json
вида {"<строка>": ["имя", …]}. Приёмка клеток от этой проверки не меняется; число попаданий идёт в отчёт.
  aug_forbidden.py rows rows.json deviations.json rows_aug.json   — дополненный список строк
  aug_forbidden.py accepted final_cells.json                       — файлы принятых клеток (через пробел)
  aug_forbidden.py summary aug_cells.json aug_check.json           — число клеток с попаданиями"""
import json
import sys


def main(argv):
    cmd = argv[1]
    if cmd == "rows":
        rows = json.load(open(argv[2], encoding="utf-8"))
        dev = json.load(open(argv[3], encoding="utf-8"))
        unknown = [r for r in dev if r not in rows]
        for row, names in dev.items():
            if row in rows:
                cur = list(rows[row]["forbidden"])
                rows[row]["forbidden"] = cur + [n for n in names if n not in cur]
        json.dump(rows, open(argv[4], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("находок:", sum(len(v) for v in dev.values()), "строк без такого имени:", unknown)
    elif cmd == "accepted":
        cells = json.load(open(argv[2], encoding="utf-8"))["cells"]
        print(" ".join(r["file"] for r in cells if r.get("verdict") == "accept"))
    elif cmd == "summary":
        cells = json.load(open(argv[2], encoding="utf-8"))["cells"]
        hits = [{"file": r["file"], "hits": (r.get("report") or {}).get("forbidden_hits", [])}
                for r in cells if r.get("verdict") == "forbidden"]
        verdicts = {}
        for r in cells:
            verdicts[r.get("verdict")] = verdicts.get(r.get("verdict"), 0) + 1
        # имена из списка, которых нет в окружении (опечатка в находке видна здесь, а не молчаливым «0 попаданий»)
        missing = sorted({n for r in cells for n in (r.get("report") or {}).get("forbidden_missing", [])})
        out = {"checked": len(cells), "hit_cells": len(hits), "hits": hits, "verdicts": verdicts,
               "names_missing_in_env": missing}
        json.dump(out, open(argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("дополненный список: проверено", len(cells), "клеток, с попаданиями", len(hits))
    else:
        print("команда: rows | accepted | summary")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
