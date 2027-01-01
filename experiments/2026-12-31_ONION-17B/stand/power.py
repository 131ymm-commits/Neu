"""Мощность и соперники: каким выйдет вердикт, если мир устроен так-то. Счёт ведёт сам tally.py.

power.py МИРОВ [ПАПКА_ПРОБЫ…] — печатает таблицы. По пробе берутся доли промахов простой ветви, без неё — придуманные доли трёх видов.
Проба мала, поэтому доля каждой программы сдвигается наугад; случаи одной программы падают кучей; у каждой программы выигрыш свой, вокруг среднего.
Форма работы снята с двух плёнок (numfmt, cprepro): долго не работает ничего, потом сразу большая часть случаев, дальше мелкие правки, пока не кончатся деньги. Сбережённое базой уходит в те же правки.
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from statistics import mean, median

import loop
import tally

PROGRAMS, CAP = 17, 0.18                 # программ и предел одного прогона, долларов
UNEVEN = 0.4                             # разброс выигрыша между программами, в логарифме: догадка
AGAIN = 0.6                              # разброс доли промахов между попытками одной программы, в логитах: догадка; в первой пробе вышло 1,28, но там судьи из 6–23 случаев
FIRST, DEAR, PRICE = 0.07, 0.5, 0.2      # деньги до первой работающей версии: обычные и их разброс между программами и между попытками, в логарифме; догадки, на плёнках 0,083 и 0,144,
LATE = (0.11, 0.14)                      # поэтому рядом — миры, где она готова позже: 0,11 — середина между плёнками, 0,14 — как у numfmt
START = (0.6, 1.0)                       # такую часть того, что программа пройдёт в конце, проходит первая работающая версия; на плёнках 0,80 и 1,00
EDIT = 0.01                              # столько в среднем стоит одна правка; на плёнке cprepro шесть рекордов с шагом около цента
GAIN, EVEN = (0.1, 0.5), 0.015           # что даёт правка: у одной половины программ — такую часть оставшегося, у другой — полтора пункта; на плёнке cprepro рост ровный
GRAIN, SOLVED = 0.004, 0.02              # меньше GRAIN — это меньше одного случая, правка впустую; если промахов меньше SOLVED, открытые случаи сошлись все и работа кончилась
# во сколько раз меньше промахов при бесконечных деньгах, во сколько раз больше денег на ту же работу, у какой доли программ база помогает
WAYS = {"база бесполезна": (1.0, 1.0, 1), "бесполезна и удлиняет работу": (1.0, 1.2, 1), "помогает как у LEGO": (0.71, 1.34, 1), "помогает на трети": (0.7, 1.0, 1),
        "вдвое, но лишь у трети программ": (0.5, 1.0, 1 / 3), "впятеро, но лишь у трети программ": (0.2, 1.0, 1 / 3), "ровно порог: вдвое": (0.5, 1.0, 1), "в два с половиной раза": (0.4, 1.0, 1),
        "втрое": (1 / 3, 1.0, 1), "вдвое, но дороже на четверть": (0.5, 1.25, 1), "ровно порог: дешевле на треть": (1.0, 2 / 3, 1), "дешевле вдвое": (1.0, 0.5, 1), "дешевле втрое": (1.0, 1 / 3, 1),
        "вдвое вернее и на треть дешевле": (0.5, 2 / 3, 1), "вредит": (1.3, 1.3, 1)}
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


def attempt(draw: random.Random, top: float, first: float, dear: float, even: bool) -> tuple[list[list[float]], float]:
    """Плёнка одного прогона и его цена. top — доля случаев, которую программа прошла бы при бесконечных деньгах, first — деньги до первой работающей версии, dear — во сколько раз дороже каждый шаг."""
    money, path = first * dear, [[0.0, 0.0]]
    if money > CAP:
        return path, CAP
    have, last = top * draw.uniform(*START), money
    path.append([money, have])
    while have < 1 - SOLVED:
        money += EDIT * dear * draw.expovariate(1)
        if money - last > loop.STUCK * CAP:
            return path, min(last + loop.STUCK * CAP * draw.uniform(1, 1.25), CAP)
        if money > loop.OVER * CAP:
            return path, draw.uniform(loop.OVER * CAP, CAP)
        more = min(EVEN, top - have) if even else (top - have) * draw.uniform(*GAIN)
        if more > GRAIN:
            have, last = have + more, money
            path.append([money, have])
    return path, money


def world(draw: random.Random, errors: float, price: float, part: float, levels: list[float], again: float, usual: float) -> list[dict]:
    rows, helped = [], set(draw.sample(range(PROGRAMS), round(part * PROGRAMS)))
    for prog in range(PROGRAMS):
        level, first, even = shift(draw, draw.choice(levels), 0.6), math.exp(draw.gauss(math.log(usual), DEAR)), prog % 2 == 1
        ours = (errors if prog in helped else 1.0) * math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for arm, much, dear in ((tally.BASE, 1.0, 1.0), (tally.OURS, ours, price)):
            path, paid = attempt(draw, 1 - shift(draw, min(level * much, 1.0), again), first, dear * math.exp(draw.gauss(0, PRICE)), even)
            rows.append({"программа": f"p{prog:02}", "ветвь": arm, "повтор": 1, "конец": "модель закончила", "врозь": False, "цена": paid, "состояния": path, "случаев": {"закрытые": 1.0}, "верно": {"закрытые": path[-1][1]}})
    return rows


def play(draw: random.Random, way: tuple[float, float, float], levels: list[float], again: float, usual: float = FIRST) -> dict:
    """Один мир: приговор и то, на чём он стоит."""
    about = tally.lines(tally.pairs(world(draw, *way, levels, again, usual)))
    found = tally.compare(*tally.table(about))
    return {"приговор": tally.verdict(found), "промахов": found["промахов во сколько раз"]["точка"], "дорога": found["денег по дороге во сколько раз"]["точка"], "провал": tally.failure(found),
            "промахи простой": mean(line["промахи"][tally.BASE] for line in about.values()), "всего": sum(sum(line["цена"].values()) for line in about.values())}


def main() -> None:
    worlds, kinds = int(sys.argv[1]) if len(sys.argv) > 1 else 1000, dict(GUESSES)
    if len(sys.argv) > 2:
        kinds["по пробе"] = seen(sys.argv[2:])
    print("программ", PROGRAMS, "| миров", worlds, "| предел прогона", CAP)
    last = list(kinds.items())[-1]
    for name, levels, again, usual in [(*kind, AGAIN, FIRST) for kind in kinds.items()] + [(*last, other, FIRST) for other in (AGAIN / 2, AGAIN * 2)] + [(*last, AGAIN, other) for other in LATE]:
        print(f"{name}: доли промахов простой ветви при бесконечных деньгах {[round(level, 3) for level in levels]}, разброс попыток {again}, первая работающая версия обычно за {usual}")
        print(f"  {'мир':36} | промахов во сколько раз | денег по дороге | да: вернее   да: дешевле   не решено   нет | провал | промахи простой | всего, $")
        for what, way in WAYS.items():
            draw = random.Random(f"ONION-17B/мощность/{what}/{name}/{again}" + f"/{usual}" * (usual != FIRST))
            found = [play(draw, way, levels, again, usual) for _ in range(worlds)]
            words = [one["приговор"] for one in found]
            print(f"  {what:36} | {median(one['промахов'] for one in found):23.2f} | {median(one['дорога'] for one in found):15.2f} | "
                  + " ".join(f"{100 * words.count(kind) / worlds:{wide}.1f}" for kind, wide in (("да: промахов вдвое меньше", 10), ("да: дешевле на треть", 13), ("не решено", 11), ("нет", 5)))
                  + f" | {100 * mean(one['провал'] for one in found):6.1f} | {mean(one['промахи простой'] for one in found):15.2f} | {mean(one['всего'] for one in found):5.2f}", flush=True)


if __name__ == "__main__":
    main()
