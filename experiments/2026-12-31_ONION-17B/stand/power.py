"""Мощность и соперники: каким выйдет вердикт, если мир устроен так-то. Счёт ведёт сам tally.py.

power.py МИРОВ [ПАПКА_ПРОБЫ…] — печатает таблицы. По пробе берутся доли промахов простой ветви, без неё — придуманные доли трёх видов.
Проба мала, поэтому доля каждой программы сдвигается наугад; случаи одной программы падают кучей; у каждой программы выигрыш свой, вокруг среднего.
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from statistics import mean, median

import tally

PROGRAMS = 17
UNEVEN = 0.4                             # разброс выигрыша между программами, в логарифме: догадка
AGAIN = 0.6                              # разброс доли промахов между попытками одной программы, в логитах: догадка; в первой пробе вышло 1,28, но там судьи из 6–23 случаев
PRICE, DEAR = 0.3, 0.6                   # разброс цены между попытками и между программами, в логарифме; в первой пробе 0,20 и 0,66
# во сколько раз меньше промахов, во сколько раз дороже, у какой доли программ база помогает
WAYS = {"база бесполезна": (1.0, 1.0, 1), "бесполезна и удлиняет работу": (1.0, 1.2, 1), "помогает как у LEGO": (0.71, 1.34, 1), "помогает на трети": (0.7, 1.0, 1),
        "вдвое, но лишь у трети программ": (0.5, 1.0, 1 / 3), "впятеро, но лишь у трети программ": (0.2, 1.0, 1 / 3), "ровно порог: вдвое": (0.5, 1.0, 1), "в два с половиной раза": (0.4, 1.0, 1),
        "втрое": (1 / 3, 1.0, 1), "вдвое, но дороже на четверть": (0.5, 1.25, 1), "ровно порог: дешевле на треть": (1.0, 2 / 3, 1), "дешевле вдвое": (1.0, 0.5, 1), "вредит": (1.3, 1.3, 1)}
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


def world(draw: random.Random, errors: float, price: float, part: float, levels: list[float], repeats: int, again: float) -> list[dict]:
    rows, helped = [], set(draw.sample(range(PROGRAMS), round(part * PROGRAMS)))
    for prog in range(PROGRAMS):
        level, cost = shift(draw, draw.choice(levels), 0.6), math.exp(draw.gauss(math.log(0.08), DEAR))
        ours = (errors if prog in helped else 1.0) * math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for repeat in range(1, repeats + 1):
            for arm, much, dear in ((tally.BASE, 1.0, 1.0), (tally.OURS, ours, price)):
                rows.append({"программа": f"p{prog:02}", "ветвь": arm, "повтор": repeat, "конец": "модель закончила", "цена": min(cost * dear * math.exp(draw.gauss(0, PRICE)), 0.15),
                             "случаев": {"закрытые": 1.0, "открытые": 1.0}, "верно": dict.fromkeys(("закрытые", "открытые"), 1 - shift(draw, min(level * much, 1.0), again))})
    return rows


def judged(rows: list[dict]) -> dict:
    return tally.compare(*tally.table(tally.pairs(rows)))


def play(draw: random.Random, way: tuple[float, float, float], levels: list[float], again: float) -> tuple[str, bool, float]:
    """Один мир от первого прохода до вердикта: чем кончилось, остановились ли на первом, во сколько раз меньше вышло промахов."""
    rows = world(draw, *way, levels, 2, again)
    early = judged([row for row in rows if row["повтор"] == 1])
    seen = early if tally.hopeless(early) else judged(rows)
    return tally.verdict(seen).split(":")[0], seen is early, seen["промахов во сколько раз"]["точка"]


def main() -> None:
    worlds, kinds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000, dict(GUESSES)
    if len(sys.argv) > 2:
        kinds["по пробе"] = seen(sys.argv[2:])
    print("программ", PROGRAMS, "| проходов до двух | миров", worlds)
    for name, levels, again in [(name, levels, AGAIN) for name, levels in kinds.items()] + [(list(kinds)[-1], list(kinds.values())[-1], other) for other in (AGAIN / 2, AGAIN * 2)]:
        print(f"{name}: доли промахов простой ветви {[round(level, 3) for level in levels]}, разброс попыток {again}")
        print(f"  {'мир':36} | промахов во сколько раз |   да   не решено   нет | конец после первого прохода")
        for what, way in WAYS.items():
            draw = random.Random(f"ONION-17B/мощность/{what}/{name}/{again}")
            found = [play(draw, way, levels, again) for _ in range(worlds)]
            words = [word for word, _, _ in found]
            print(f"  {what:36} | {median(times for _, _, times in found):23.2f} | " + "   ".join(f"{100 * words.count(kind) / worlds:5.1f}" for kind in ("да", "не решено", "нет")) + f" | {100 * mean(early for _, early, _ in found):5.1f}", flush=True)


if __name__ == "__main__":
    main()
