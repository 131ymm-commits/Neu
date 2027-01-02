#!/usr/bin/env python3
"""ТЕНЗОР-01: разрешён ли повтор итогового задания (FINAL=2; PREREG §3, Г1; совет 92).
Повтор — только если в FINAL=1 не прошёл страж батареи или сверка замороженных файлов.
Запуск: final_gate.py guard.json timing.json → код 0 — повтор разрешён, 1 — нет (или вывода FINAL=1 нет)."""
import json
import sys


def main(argv):
    try:
        g = json.load(open(argv[1], encoding="utf-8"))
        t = json.load(open(argv[2], encoding="utf-8"))
    except (OSError, ValueError, IndexError):
        print("нет вывода FINAL=1 (guard.json, timing.json)")
        return 1
    ok_before = bool(g.get("battery_ok")) and t.get("frozen") == "ok"
    print("страж FINAL=1:", g.get("battery_ok"), "замороженные файлы:", t.get("frozen"),
          "→ повтор", "не разрешён" if ok_before else "разрешён")
    return 1 if ok_before else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
