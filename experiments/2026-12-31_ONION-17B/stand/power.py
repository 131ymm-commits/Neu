"""Мощность: сколько раз из ста план найдёт выигрыш, если он есть, и сколько раз — если его нет. Счёт ведёт сам tally.py.

power.py МИРОВ [ПАПКА_ПРОБЫ…] — печатает таблицу. По пробе берутся доли промахов простой ветви, без неё — придуманные доли трёх видов.
Проба мала, поэтому доля каждой программы сдвигается наугад; случаи одной программы падают кучей; у каждой программы выигрыш свой, вокруг среднего.
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from statistics import mean

import tally

PROGRAMS = 17
UNEVEN = 0.4                             # разброс выигрыша между программами, в логарифме
AGAIN = 0.08                             # на сколько расходятся доли промахов двух попыток одной программы, ст. откл. у половинной доли
PRICE, DEAR = 0.35, 0.5                  # разброс цены между попытками и между программами, в логарифме
WAYS = [(1.0, 1.0), (1.0, 1.1), (1.0, 1.34), (0.7, 1.0), (0.5, 1.0), (0.4, 1.0), (1 / 3, 1.0), (0.5, 1.25), (0.7, 0.8), (1.0, 2 / 3), (1.0, 0.5), (1.3, 1.3)]
GUESSES = {"ровно": [0.15, 0.25, 0.35], "трудные": [0.3, 0.5, 0.7], "горбами": [0.01, 0.02, 0.3, 0.8]}


def seen(folders: list[str]) -> list[float]:
    """Доли промахов простой ветви в пробе, по программам."""
    found = defaultdict(list)
    for row in tally.load(folders):
        if row["ветвь"] == tally.BASE and row["конец"] not in tally.SPOILED:
            found[row["программа"]].append(tally.missed(row))
    return [mean(shares) for shares in found.values()]


def shift(draw: random.Random, share: float, wide: float) -> float:
    """Сдвиг доли в логитах: из отрезка 0…1 она не выйдет."""
    share = min(max(share, 0.003), 0.997)
    return 1 / (1 + math.exp(-math.log(share / (1 - share)) - draw.gauss(0, wide)))


def world(draw: random.Random, errors: float, price: float, levels: list[float], repeats: int) -> list[dict]:
    rows = []
    for prog in range(PROGRAMS):
        level, cost, ours = shift(draw, draw.choice(levels), 0.6), math.exp(draw.gauss(math.log(0.08), DEAR)), math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for repeat in range(1, repeats + 1):
            for arm, much, dear in ((tally.BASE, 1.0, 1.0), (tally.OURS, errors * ours, price)):
                rows.append({"программа": f"p{prog:02}", "ветвь": arm, "повтор": repeat, "конец": "модель закончила", "цена": min(cost * dear * math.exp(draw.gauss(0, PRICE)), 0.15),
                             "случаев": {"закрытые": 1.0, "открытые": 1.0}, "верно": dict.fromkeys(("закрытые", "открытые"), 1 - shift(draw, min(level * much, 1.0), 4 * AGAIN))})
    return rows


def judged(rows: list[dict]) -> dict:
    return tally.compare(*tally.table(tally.pairs(rows)))


def play(draw: random.Random, errors: float, price: float, levels: list[float]) -> tuple[str, bool]:
    """Один мир от первого прохода до вердикта: чем кончилось и остановились ли на первом."""
    rows = world(draw, errors, price, levels, 2)
    early = judged([row for row in rows if row["повтор"] == 1])
    if tally.hopeless(early):
        return tally.verdict(early).split(":")[0], True
    return tally.verdict(judged(rows)).split(":")[0], False


def main() -> None:
    worlds, kinds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000, dict(GUESSES)
    if len(sys.argv) > 2:
        kinds["по пробе"] = seen(sys.argv[2:])
    print("программ", PROGRAMS, "| проходов до двух | миров", worlds)
    for name, levels in kinds.items():
        print(f"{name}: доли промахов простой ветви {[round(level, 3) for level in levels]}")
        print("  промахов×  цена× |   да   не решено   нет | остановлен после первого прохода")
        for errors, price in WAYS:
            draw = random.Random(f"ONION-17B/мощность/{errors}/{price}/{name}")
            found = [play(draw, errors, price, levels) for _ in range(worlds)]
            words = [word for word, _ in found]
            print(f"  {errors:9.2f} {price:6.2f} | " + "   ".join(f"{100 * words.count(kind) / worlds:5.1f}" for kind in ("да", "не решено", "нет")) + f" | {100 * mean(early for _, early in found):5.1f}", flush=True)


if __name__ == "__main__":
    main()
