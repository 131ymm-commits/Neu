"""Мощность: сколько раз из ста план найдёт выигрыш, если он есть, и сколько раз — если его нет. Счёт ведёт сам tally.py.

power.py [МИРОВ] — печатает таблицу. Доля промахов с нуля у утилит разная. «Ровно» — у всех около 12 %,
вдвое больше или меньше — обычное дело; «горбами» — у половины около 1 %, у половины около 25 %. Случаи одной программы падают кучей: один промах — сразу
несколько случаев. Цена прогона гуляет на 35 %. У каждой утилиты выигрыш свой, вокруг среднего.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import tally

HERE = Path(__file__).resolve().parent


def write(draw: random.Random, share: float, cases: int, clump: float) -> int:
    """Промахи одной программы: доля своя у каждой программы, вокруг доли утилиты."""
    share = min(max(share, 1e-4), 0.95)
    strength = 1 / clump - 1
    own = draw.betavariate(share * strength, (1 - share) * strength)
    return sum(draw.random() < own for _ in range(cases))


def world(draw: random.Random, cases: dict[str, int], errors: float, price: float, repeats: int, humps: bool, clump: float = 0.1, uneven: float = 0.4) -> list[dict]:
    rows = []
    for prog, count in cases.items():
        middle, wide = ((0.25, 0.5) if draw.random() < 0.5 else (0.01, 0.7)) if humps else (0.12, 0.7)
        level = math.exp(draw.gauss(math.log(middle), wide))
        cost = math.exp(draw.gauss(math.log(0.04), 0.4))
        ours = math.exp(draw.gauss(-uneven ** 2 / 2, uneven))  # у каждой утилиты выигрыш свой
        for repeat in range(1, repeats + 1):
            for arm, much, dear in (("scratch", 1.0, 1.0), ("kit", errors * ours, price)):
                bad = write(draw, level * much, count, clump)
                rows.append({"утилита": prog, "ветвь": arm, "повтор": repeat, "конец": "модель закончила", "цена": cost * dear * math.exp(draw.gauss(0, 0.35)),
                             "случаев": {"закрытые": count, "открытые": 10}, "верно": {"закрытые": count - bad, "открытые": 10}, "верно со словами": {"закрытые": 0, "открытые": 0}})
    return rows


def main() -> None:
    worlds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    choice = json.loads((HERE.parent / "choice.json").read_text())
    cases = {prog: choice["утилиты"][prog]["случаев"] - min(10, choice["утилиты"][prog]["случаев"] // 3) for prog in choice["проверка"]}
    print("утилит", len(cases), "закрытых случаев", cases)
    print("повторов  промахи   промахов×  цена× | остановлен после первого повтора | да | не решено | нет")
    ways = [(1.0, 1.0), (0.7, 1.0), (0.5, 1.0), (0.4, 1.0), (1 / 3, 1.0), (1.0, 2 / 3), (1.0, 0.5), (1.3, 1.3)]
    for repeats, humps in ((2, False), (2, True), (3, False), (3, True)):
        for errors, price in ways:
            draw = random.Random(f"ONION-17B/мощность/{repeats}/{errors}/{price}/{humps}")
            count = {"стоп": 0, "да": 0, "не решено": 0, "нет": 0}
            for _ in range(worlds):
                rows = world(draw, cases, errors, price, repeats, humps)
                first = [row for row in rows if row["повтор"] == 1]
                if tally.hopeless(tally.compare(tally.by_utility(first, "kit"), tally.by_utility(first, "scratch"))):
                    count["стоп"] += 1
                    continue
                count[tally.verdict(tally.compare(tally.by_utility(rows, "kit"), tally.by_utility(rows, "scratch"))).split(":")[0]] += 1
            print(f"{repeats:8}  {'горбами' if humps else 'ровно':8} {errors:10.2f} {price:6.2f} | " + " | ".join(f"{100 * value / worlds:5.1f}" for value in count.values()), flush=True)


if __name__ == "__main__":
    main()
