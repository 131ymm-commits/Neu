"""Мощность: сколько раз из ста план найдёт выигрыш, если он есть, и сколько раз — если его нет. Счёт ведёт сам tally.py.

power.py МИРОВ [ПАПКА_ПРОБЫ ВЕТВЬ] — печатает таблицу.
По пробе: доля промахов утилиты — одна из увиденных в пробе, сдвинутая наугад; оттуда же — насколько расходятся две программы одной утилиты и как гуляет цена.
Без пробы — придуманные доли двух видов. «Ровно»: у всех около 12 %, вдвое больше или меньше — обычное дело. «Горбами»: у половины около 1 %, у половины около 25 %.
Случаи одной программы падают кучей: один промах — сразу несколько случаев. У каждой утилиты выигрыш свой, вокруг среднего.
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean

import tally

HERE = Path(__file__).resolve().parent
UNEVEN = 0.4                             # разброс выигрыша между утилитами, в логарифме
WAYS = [(1.0, 1.0), (0.7, 1.0), (0.5, 1.0), (0.4, 1.0), (1 / 3, 1.0), (1.0, 2 / 3), (1.0, 0.5), (1.3, 1.3)]


@dataclass
class Habits:
    """Чего ждать от простой ветви."""
    name: str
    levels: list[tuple[float, float]] = field(default_factory=list)  # доля промахов и её разброс в логарифме; каждая утилита берёт одну пару наугад
    clump: float = 0.1                   # насколько промахи одной программы держатся вместе: 0 — порознь, 1 — всё или ничего
    price: float = 0.35                  # разброс цены между программами одной утилиты, в логарифме


GUESSES = [Habits("ровно", [(0.12, 0.7)]), Habits("горбами", [(0.25, 0.5), (0.01, 0.7)])]


def seen(folder: str, arm: str) -> Habits:
    """То же, но из пробы."""
    runs = defaultdict(list)
    for row in tally.load([folder])[0]:
        if row["ветвь"] == arm and row["конец"] not in tally.SPOILED:
            runs[row["утилита"]].append(row)
    levels, apart, whole, prices = [], 0.0, 0.0, []
    for rows in runs.values():
        count, shares = rows[0]["случаев"]["закрытые"], [tally.missed(row) / row["случаев"]["закрытые"] for row in rows]
        share = mean(shares)
        levels.append(((share * count * len(rows) + 0.25) / (count * len(rows) + 0.5), 0.3))
        if len(rows) > 1:
            apart += sum((one - share) ** 2 for one in shares) / (len(rows) - 1) - share * (1 - share) / count
            whole += share * (1 - share) * (1 - 1 / count)
            logs = [math.log(row["цена"]) for row in rows]
            prices.append(sum((one - mean(logs)) ** 2 for one in logs) / (len(logs) - 1))
    return Habits(f"по пробе, {arm}", levels, min(max(apart / whole if whole else 0.0, 0.02), 0.9), math.sqrt(mean(prices)))


def write(draw: random.Random, share: float, cases: int, clump: float) -> int:
    """Промахи одной программы: доля своя у каждой программы, вокруг доли утилиты."""
    share = min(max(share, 1e-4), 0.95)
    strength = 1 / clump - 1
    own = draw.betavariate(share * strength, (1 - share) * strength)
    return sum(draw.random() < own for _ in range(cases))


def world(draw: random.Random, cases: dict[str, int], errors: float, price: float, repeats: int, habits: Habits) -> list[dict]:
    rows = []
    for prog, count in cases.items():
        middle, wide = draw.choice(habits.levels)
        level = math.exp(draw.gauss(math.log(middle), wide))
        cost = math.exp(draw.gauss(math.log(0.04), 0.4))
        ours = math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for repeat in range(1, repeats + 1):
            for arm, much, dear in (("scratch", 1.0, 1.0), ("kit", errors * ours, price)):
                bad = write(draw, level * much, count, habits.clump)
                rows.append({"утилита": prog, "ветвь": arm, "повтор": repeat, "конец": "модель закончила", "цена": cost * dear * math.exp(draw.gauss(0, habits.price)),
                             "случаев": {"закрытые": count, "открытые": 10}, "верно": {"закрытые": count - bad, "открытые": 10}, "верно со словами": {"закрытые": 0, "открытые": 0}})
    return rows


def play(draw: random.Random, cases: dict[str, int], errors: float, price: float, repeats: int, habits: Habits) -> str:
    """Один мир от первого повтора до вердикта."""
    rows = world(draw, cases, errors, price, repeats, habits)
    first = [row for row in rows if row["повтор"] == 1]
    if tally.hopeless(tally.compare(tally.by_utility(first, "kit"), tally.by_utility(first, "scratch"))):
        return "стоп"
    return tally.verdict(tally.compare(tally.by_utility(rows, "kit"), tally.by_utility(rows, "scratch"))).split(":")[0]


def main() -> None:
    worlds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    choice = json.loads((HERE.parent / "choice.json").read_text())
    cases = {prog: choice["утилиты"][prog]["случаев"] - min(10, choice["утилиты"][prog]["случаев"] // 3) for prog in choice["проверка"]}
    kinds = [seen(sys.argv[2], arm) for arm in sys.argv[3].split(",")] if len(sys.argv) > 3 else GUESSES
    print("утилит", len(cases), "закрытых случаев", cases)
    for habits in kinds:
        print(habits.name, "| доли промахов", [round(level, 3) for level, _ in habits.levels], "| куча", round(habits.clump, 3), "| разброс цены", round(habits.price, 3))
    print(f"{'повторов':8}  {'промахи':20} промахов×  цена× | остановлен после первого повтора | да | не решено | нет")
    for repeats in (2, 3):
        for habits in kinds:
            for errors, price in WAYS:
                draw = random.Random(f"ONION-17B/мощность/{repeats}/{errors}/{price}/{habits.name}")
                found = [play(draw, cases, errors, price, repeats, habits) for _ in range(worlds)]
                print(f"{repeats:8}  {habits.name:20} {errors:9.2f} {price:6.2f} | " + " | ".join(f"{100 * found.count(kind) / worlds:5.1f}" for kind in ("стоп", "да", "не решено", "нет")), flush=True)


if __name__ == "__main__":
    main()
