"""Мощность и соперники: каким выйдет вердикт, если мир устроен так-то. Счёт ведёт сам tally.py.

power.py МИРОВ ПАПКИ_ПРОБ… — печатает таблицы. Доли промахов простой ветви берутся из проб, рядом — придуманные доли трёх видов.
Проб мало, поэтому доля каждой программы сдвигается наугад; случаи одной программы падают кучей; у каждой программы выигрыш свой, вокруг среднего.
Форма работы снята с трёх плёнок (numfmt дважды, cprepro): долго не работает ничего, потом сразу большая часть случаев, дальше мелкие правки, пока не кончатся деньги. Сбережённое базой уходит в те же правки.
"""
from __future__ import annotations

import math
import random
import sys
from collections import defaultdict
from multiprocessing import Pool
from statistics import mean, median

import loop
import tally

PROGRAMS, CAP = 12, 0.25                 # программ и предел одного прогона, долларов
UNEVEN = 0.4                             # разброс выигрыша между программами, в логарифме: догадка
AGAIN = 0.6                              # разброс доли промахов между попытками одной программы, в логитах: догадка; в первой пробе вышло 1,28, но там судьи из 6–23 случаев
FIRST, DEAR = 0.10, 0.5                  # деньги до первой работающей версии: обычные — середина трёх плёнок (0,083, 0,104 и 0,107, если вычесть обрывки второй пробы) — и разброс между программами, в логарифме: догадка
PRICE = 0.2                              # разброс цены между попытками одной программы, в логарифме: догадка по утилитам первой пробы; рядом считается 0,35 и 0,5
START = (0.6, 1.0)                       # такую часть того, что программа пройдёт в конце, проходит первая работающая версия; на плёнках 0,71, 0,79 и 1,00
EDIT = 0.01                              # столько в среднем стоит одна правка; на плёнке cprepro шесть рекордов с шагом около цента, на второй плёнке numfmt — девять с шагом в треть цента
GAIN, EVEN = (0.1, 0.5), 0.015           # что даёт правка: у одной половины программ — такую часть оставшегося, у другой — полтора пункта; на плёнке cprepro рост ровный
GRAIN, SOLVED = 0.004, 0.02              # меньше GRAIN — это меньше одного случая, правка впустую; если промахов меньше SOLVED, открытые случаи сошлись все и работа кончилась
# во сколько раз меньше промахов при бесконечных деньгах; во сколько раз больше денег на ту же работу; у какой доли программ база что-то меняет; во сколько раз меньше денег до первой работающей версии, если дальше всё как обычно
WAYS = {"база бесполезна": (1.0, 1.0, 1, 1.0), "бесполезна и удлиняет работу": (1.0, 1.2, 1, 1.0), "начинает раньше на четверть": (1.0, 1.0, 1, 0.75), "начинает вдвое раньше": (1.0, 1.0, 1, 0.5),
        "найти и править самому, LEGO": (0.90, 1.12, 1, 1.0), "весь приём LEGO": (0.75, 1.16, 1, 1.0), "то же, но куски чужие, LEGO": (0.80, 1.16, 1, 1.0), "помогает на трети": (0.7, 1.0, 1, 1.0), "впятеро, но лишь у трети программ": (0.2, 1.0, 1 / 3, 1.0),
        "ровно порог: вдвое": (0.5, 1.0, 1, 1.0), "в два с половиной раза": (0.4, 1.0, 1, 1.0), "втрое": (1 / 3, 1.0, 1, 1.0), "вдвое, но дороже на четверть": (0.5, 1.25, 1, 1.0),
        "ровно порог: дешевле на треть": (1.0, 2 / 3, 1, 1.0), "дешевле вдвое": (1.0, 0.5, 1, 1.0), "вдвое вернее и на треть дешевле": (0.5, 2 / 3, 1, 1.0),
        "то же, но у двух третей программ": (0.5, 2 / 3, 2 / 3, 1.0), "то же, но у половины программ": (0.5, 2 / 3, 1 / 2, 1.0), "вредит": (1.3, 1.3, 1, 1.0)}
GUESSES = {"ровно": [0.15, 0.25, 0.35], "трудные": [0.3, 0.5, 0.7], "горбами": [0.01, 0.02, 0.3, 0.8]}


def seen(folders: list[str]) -> list[float]:
    """Доли промахов в пробах, по программам. Из попыток, где кусков базы нет, берётся лучшая: нужны промахи при бесконечных деньгах, а остальные попытки деньги оборвали раньше."""
    found = defaultdict(list)
    for row in tally.load(folders):
        if not row["куски"] and row["конец"] not in tally.SPOILED:
            found[row["программа"]].append(tally.missed(row))
    return [min(shares) for shares in found.values()]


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


def world(draw: random.Random, errors: float, price: float, part: float, early: float, levels: list[float], again: float, usual: float) -> list[dict]:
    rows, helped = [], set(draw.sample(range(PROGRAMS), round(part * PROGRAMS)))
    for prog in range(PROGRAMS):
        level, first, even = shift(draw, draw.choice(levels), 0.6), math.exp(draw.gauss(math.log(usual), DEAR)), prog % 2 == 1
        less, much, soon = (errors, price, early) if prog in helped else (1.0, 1.0, 1.0)
        less *= math.exp(draw.gauss(-UNEVEN ** 2 / 2, UNEVEN))
        for arm, share, dear, start in ((tally.BASE, level, 1.0, first), (tally.OURS, min(level * less, 1.0), much, first * soon)):
            path, paid = attempt(draw, 1 - shift(draw, share, again), start, dear * math.exp(draw.gauss(0, PRICE)), even)
            rows.append({"программа": f"p{prog:02}", "ветвь": arm, "повтор": 1, "конец": "модель закончила", "врозь": False, "цена": paid, "состояния": path, "случаев": {"закрытые": 1.0}, "верно": {"закрытые": path[-1][1]}})
    return rows


def play(draw: random.Random, way: tuple[float, float, float, float], levels: list[float], again: float, usual: float) -> dict:
    """Один мир: приговор и то, на чём он стоит."""
    about = tally.lines(tally.pairs(world(draw, *way, levels, again, usual)))
    found = tally.compare(*tally.table(about))
    return {"приговор": tally.verdict(found), "промахов": found["промахов во сколько раз"]["точка"], "дорога": found["денег по дороге во сколько раз"]["точка"], "провал": tally.failure(found),
            "промахи простой": mean(line["промахи"][tally.BASE] for line in about.values()), "всего": sum(sum(line["цена"].values()) for line in about.values()), "закрыта": tally.closed(found, True)}


def block(task: tuple) -> str:
    """Таблица одного набора предположений. Каждая считается в своём процессе, поэтому постоянные здесь можно менять."""
    global PROGRAMS, CAP, EDIT, PRICE
    worlds, name, levels, again, usual, (PROGRAMS, CAP), EDIT, PRICE = task
    said = [f"{name}: программ {PROGRAMS} по {CAP} $ на прогон; доли промахов простой ветви при бесконечных деньгах {[round(level, 3) for level in levels]}, разброс попыток {again}, первая работающая версия обычно за {usual}, правка за {EDIT}, разброс цены {PRICE}",
            f"  {'мир':36} | промахов во сколько раз | денег по дороге | да: вернее   да: дешевле   не решено   нет | провал | промахи простой | всего, $ | простая хуже половины | дешевле 5 $ | закроет линию"]
    for what, way in WAYS.items():
        draw = random.Random(f"ONION-17B/мощность/{what}/{said[0]}")
        found = [play(draw, way, levels, again, usual) for _ in range(worlds)]
        words = [one["приговор"] for one in found]
        said.append(f"  {what:36} | {median(one['промахов'] for one in found):23.2f} | {median(one['дорога'] for one in found):15.2f} | "
                    + " ".join(f"{100 * words.count(kind) / worlds:{wide}.1f}" for kind, wide in (("да: промахов вдвое меньше", 10), ("да: дешевле на треть", 13), ("не решено", 11), ("нет", 5)))
                    + f" | {100 * mean(one['провал'] for one in found):6.1f} | {mean(one['промахи простой'] for one in found):15.2f} | {mean(one['всего'] for one in found):8.2f} | "
                    + " | ".join(f"{100 * mean(map(true, found)):{wide}.1f}" for true, wide in ((lambda one: one["промахи простой"] > 0.5, 21), (lambda one: one["всего"] < 5, 11), (lambda one: one["закрыта"], 13))))
    return "\n".join(said)


def main() -> None:
    worlds, ours, films = int(sys.argv[1]), (PROGRAMS, CAP), seen(sys.argv[2:])
    print("миров в строке", worlds)
    def case(name: str, levels: list[float] = films, again: float = AGAIN, usual: float = FIRST, plan: tuple[int, float] = ours, edit: float = EDIT, price: float = PRICE) -> tuple:
        return worlds, name, levels, again, usual, plan, edit, price

    tasks = [case(name, levels) for name, levels in GUESSES.items()] + [case("по пробам")]
    tasks += [case("попытки ровнее", again=AGAIN / 2), case("попытки разнее", again=AGAIN * 2), case("работает раньше", usual=0.085), case("работает позже", usual=0.12), case("работает ещё позже", usual=0.16), case("работает совсем поздно", usual=0.20), case("правки дешевле", edit=EDIT / 3)]
    tasks += [case("цена разнее", price=0.35), case("цена ещё разнее", price=0.5), case("другой план", plan=(17, 0.18)), case("другой план, цена разнее", plan=(17, 0.18), price=0.35)]
    with Pool() as pool:
        for said in pool.imap(block, tasks):
            print(said, flush=True)


if __name__ == "__main__":
    main()
