"""Жребий: какие двенадцать программ идут в основной прогон. Тянут один раз; что plan.json с ним сходится, проверяет figures.py.

Семнадцать программ отобраны по правилу из PILOT.md. Две названы в самой базе, их нет. Из остальных на двенадцать хватает денег; первые четыре идут отдельным заданием: по ним решается, берёт ли модель куски вообще.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "plan.json"
COUNT, FIRST = 12, 4


def drawn(plan: dict) -> dict[str, list[str]]:
    lucky = random.Random("ONION-17B/жребий").sample([prog for prog in plan["отобраны"] if prog not in plan["названы в базе"]], COUNT)
    return {"проверка": lucky, "первые": lucky[:FIRST], "остальные": lucky[FIRST:]}


def main() -> None:
    plan = json.loads(PLAN.read_text())
    plan |= drawn(plan)
    PLAN.write_text("{\n" + ",\n".join(f" {json.dumps(key, ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}" for key, value in plan.items()) + "\n}\n")
    print(PLAN.read_text())


if __name__ == "__main__":
    main()
