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
PRICE, DEAR, USUAL, CAP = 0.2, 0.4, 0.08, 0.15   # деньги до лучшего счёта: разброс между попытками и между программами, в логарифме, и обычные; предел: догадки
BEND, FRAMES = 0.5, 20                   # к лучшему счёту программа идёт сначала быстро, потом медленно: доля дороги — доля денег в этой степени; столько состояний на плёнке: догадки
TAIL, SOLVED = 0.3, 0.02                 # после лучшего счёта уходит ещё такая доля предела; если промахов меньше SOLVED — считаем, что открытые случаи сошлись все и работа кончилась сразу
# во сколько раз меньше промахов, во сколько раз больше денег до своего лучшего счёта, у какой доли программ база помогает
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


def world(draw: random.Random, errors: float, price: float, part: float, levels: list[float], again: float) -> list[dict]:
    rows, helped = [], set(draw.sample(range(PROGRAMS), round(part * PROGRAMS)))
    for prog in range(PROGRAMS):
        level, cost = shift(draw, draw.choice(levels), 0.6), math.exp(draw.gauss(math.log(USUAL), DEAR))
        ours = (errors if prog in helped else 1.0) * math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for arm, much, dear in ((tally.BASE, 1.0, 1.0), (tally.OURS, ours, price)):
            share, ready = shift(draw, min(level * much, 1.0), again), min(cost * dear * math.exp(draw.gauss(0, PRICE)), CAP)
            rows.append({"программа": f"p{prog:02}", "ветвь": arm, "повтор": 1, "конец": "модель закончила", "цена": min(ready + (TAIL * CAP * draw.uniform(1.0, 1.25) if share > SOLVED else 0), CAP),
                         "состояния": [[ready * step / FRAMES, (1 - share) * (step / FRAMES) ** BEND] for step in range(FRAMES + 1)], "случаев": {"закрытые": 1.0}, "верно": {"закрытые": 1 - share}})
    return rows


def play(draw: random.Random, way: tuple[float, float, float], levels: list[float], again: float) -> tuple[str, float, float, bool]:
    """Один мир: приговор, во сколько раз меньше вышло промахов, во сколько раз больше денег до общего счёта, вышел ли провал."""
    seen = tally.compare(*tally.table(tally.pairs(world(draw, *way, levels, again))))
    return tally.verdict(seen).split(":")[0], seen["промахов во сколько раз"]["точка"], seen["денег до общего счёта во сколько раз"]["точка"], tally.failure(seen)


def main() -> None:
    worlds, kinds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000, dict(GUESSES)
    if len(sys.argv) > 2:
        kinds["по пробе"] = seen(sys.argv[2:])
    print("программ", PROGRAMS, "| миров", worlds)
    for name, levels, again in [(name, levels, AGAIN) for name, levels in kinds.items()] + [(list(kinds)[-1], list(kinds.values())[-1], other) for other in (AGAIN / 2, AGAIN * 2)]:
        print(f"{name}: доли промахов простой ветви {[round(level, 3) for level in levels]}, разброс попыток {again}")
        print(f"  {'мир':36} | промахов во сколько раз | денег до общего счёта |   да   не решено   нет   | провал")
        for what, way in WAYS.items():
            draw = random.Random(f"ONION-17B/мощность/{what}/{name}/{again}")
            found = [play(draw, way, levels, again) for _ in range(worlds)]
            words = [one[0] for one in found]
            print(f"  {what:36} | {median(one[1] for one in found):23.2f} | {median(one[2] for one in found):22.2f} | " + "   ".join(f"{100 * words.count(kind) / worlds:5.1f}" for kind in ("да", "не решено", "нет")) + f"   | {100 * mean(one[3] for one in found):5.1f}", flush=True)


if __name__ == "__main__":
    main()
