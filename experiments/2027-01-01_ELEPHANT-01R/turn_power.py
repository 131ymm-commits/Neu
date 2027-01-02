"""СЛОН-01R: таблица соперников, мощность и деньги — до данных.

  turn_power.py [МИРОВ] [ПАПОК …]

Папка в ветви решена, если сумма её общей трудности (доля rho дисперсии, одна на все ветви) и своего шума ниже порога, дающего нужную долю.
Порядок — как в задании: вторая ступень идёт, только если прошёл повтор. Правило то же, что в анализе: на первых 30 мирах каждого вида итог
сверяется с turn_analyze.checks.
Деньги: цены папок — из архива ELEPHANT-01 (со справкой) и первой пробы (без неё), по цене пакета; у «по очереди» со справкой цены нет,
берётся цена без справки, умноженная на то, во сколько раз справка удорожает группу.
"""
from __future__ import annotations

import json
import sys
from functools import cache
from math import sqrt
from pathlib import Path
from statistics import NormalDist, mean

import numpy as np

import old
import elephant_analyze as A
from turn_analyze import SIX, checks, load, student, table

ALPHA = 0.05
LEFT, SPARE = 44 - 4.6430, 0.36                 # осталось после двух проб; запас на худшую цену последнего тяжёлого вызова
# доли решённых: со справкой — одна голова, группа, по очереди; без справки — то же; rho — общая трудность папок
WORLDS = (
    ("выигрыша нет, обёртка ни при чём", (0.65, 0.65, 0.65, 0.65, 0.65, 0.65), 0.0),
    ("как в архиве, обёртка ни при чём", (0.53, 0.84, 0.84, 0.53, 0.84, 0.84), 0.0),
    ("то же, трудное трудно всем", (0.53, 0.84, 0.84, 0.53, 0.84, 0.84), 0.4),
    ("выигрыш вдвое меньше, обёртка ни при чём", (0.62, 0.775, 0.775, 0.62, 0.775, 0.775), 0.0),
    ("без справки выигрыш вдвое меньше", (0.53, 0.84, 0.84, 0.53, 0.685, 0.685), 0.0),
    ("без справки выигрыша нет", (0.53, 0.84, 0.84, 0.55, 0.55, 0.55), 0.0),
    ("без справки выигрыша нет, трудное трудно всем", (0.53, 0.84, 0.84, 0.55, 0.55, 0.55), 0.4),
    ("без справки всё наоборот, как в пробе", (0.53, 0.84, 0.84, 0.70, 0.40, 0.90), 0.0),
    ("и то и другое вдвое слабее", (0.62, 0.775, 0.775, 0.70, 0.62, 0.70), 0.0),
    ("без справки выигрыш больше", (0.53, 0.84, 0.84, 0.35, 0.90, 0.90), 0.0),
    ("по очереди лучше на 0,1 везде", (0.53, 0.84, 0.94, 0.53, 0.84, 0.94), 0.0),
    ("по очереди лучше только без справки, на 0,3", (0.53, 0.84, 0.84, 0.60, 0.60, 0.90), 0.0),
    ("по очереди хуже на 0,1 везде", (0.53, 0.84, 0.74, 0.53, 0.84, 0.74), 0.0),
)
assert len({name for name, *_ in WORLDS}) == len(WORLDS)
WORDS = {"повтор": {1: "да", -1: "наоборот", 0: "не решено"}, "справка": {1: "усиливает", -1: "ослабляет", 0: "не решено"}, "цепочка": {1: "помогает", -1: "мешает", 0: "не решено"}}


@cache
def exact(better: int, worse: int) -> float:
    return A.mcnemar(better, worse)


def paired(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    up, down = (a & ~b).sum(1), (b & ~a).sum(1)
    return np.sign(up - down) * (np.array([exact(int(x), int(y)) for x, y in zip(up, down)]) < ALPHA)


def student_p(gain: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Знак среднего и p по Стьюденту сразу для всех миров; p — по таблице из той же функции, что в анализе."""
    count = gain.shape[1]
    wide = gain.std(1, ddof=1) / sqrt(count)
    t = np.divide(gain.mean(1), wide, out=np.where(gain.mean(1) == 0, 0.0, 50.0), where=wide > 0)
    grid = np.linspace(0, 8, 1601)
    return np.sign(gain.mean(1)), np.interp(np.abs(t), grid, [student(float(x), count - 1) for x in grid])


def judge(y: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Итоги трёх проверок сразу для всех миров: +1, −1 или 0 (не решено)."""
    whole = {arm: part.astype(float) for arm, part in y.items()}
    signs = {"справка": student_p(whole["link"] - whole["one"] - whole["barelink"] + whole["bareone"]), "цепочка": student_p((whole["turn"] - whole["link"] + whole["bareturn"] - whole["barelink"]) / 2)}
    low = np.minimum(*(p for _, p in signs.values()))
    return {"повтор": paired(y["link"], y["one"])} | {name: sign * (np.where(p == low, 2 * low, np.maximum(2 * low, p)) < ALPHA) for name, (sign, p) in signs.items()}


def purse(worlds: int, sizes: list[int]) -> None:
    """Сколько стоит весь прогон: папки берутся наугад из прежних."""
    here = Path(__file__).parent
    plan = json.loads((here / "plan.json").read_text())["пилот"]
    before = {arm: [] for arm in ("one", "link")}
    for place, span in (("test", "2001-2032"), ("pilot", plan["one"])):
        rows, _ = A.load(str(old.OLD / place))
        for arm, part in table({"one": span, "link": span}, rows, share=1.0)[0].items():
            before[arm] += [one["цена"] / 2 for one in part.values()]
    bare, _ = table(plan, load([old.REPO / "gha_out" / "elephant01r_pilot"])[0])
    price = before | {f"bare{arm}": [one["цена"] / 2 for one in bare[arm].values()] for arm in ("one", "link", "turn")}
    price["turn"] = [one * mean(price["link"]) / mean(price["barelink"]) for one in price["bareturn"]]
    print("цена папки пакетом, долларов:", ", ".join(f"{arm} {mean(price[arm]):.3f}" for arm in SIX), f"| папок в основе: {[len(price[arm]) for arm in SIX]}")
    for count in sizes:
        rng = np.random.default_rng([20270102, count])
        paid = {arm: rng.choice(price[arm], (worlds, count)).sum(1) for arm in SIX}
        first, every = paid["one"] + paid["link"], sum(paid.values())
        print(f"папок {count}: первая ступень {first.mean():.2f} (95 % {np.quantile(first, 0.95):.2f}), обе {every.mean():.2f} (95 % {np.quantile(every, 0.95):.2f}, 99 % {np.quantile(every, 0.99):.2f}); "
              f"не хватит {LEFT:.2f} с запасом {SPARE}: {100 * (every > LEFT - SPARE).mean():.1f} % миров", flush=True)


def main() -> None:
    worlds, sizes = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, list(map(int, sys.argv[2:])) or [72, 76, 80]
    purse(worlds, sizes)
    for count in sizes:
        print(f"== папок {count}, миров {worlds}; проценты миров. Вторая и третья проверки — вердикты только там, где повтор прошёл; в скобках — доля от этих миров")
        for number, (name, shares, rho) in enumerate(WORLDS):
            rng = np.random.default_rng([20270101, number, count])
            hard = rng.standard_normal((worlds, count, 1)) * sqrt(rho) + rng.standard_normal((worlds, count, 6)) * sqrt(1 - rho)
            solved = dict(zip(SIX, np.moveaxis(hard < [NormalDist().inv_cdf(share) for share in shares], 2, 0)))
            found = judge(solved)
            for world in range(min(30, worlds)):
                rows = checks({arm: {seed: {"y": int(y)} for seed, y in enumerate(solved[arm][world])} for arm in SIX}, ALPHA)
                assert all(WORDS[check][int(found[check][world])] == rows[check]["итог"] for check in WORDS), (name, world)
            one, link, turn, bareone, barelink, bareturn = shares
            truth = {"повтор": link - one, "справка": link - one - barelink + bareone, "цепочка": (turn - link + bareturn - barelink) / 2}
            gate = found["повтор"] > 0
            line, wrong = [f"повтор ({truth['повтор']:+.2f}): да {100 * gate.mean():.1f}, наоборот {100 * (found['повтор'] < 0).mean():.1f}"], (found["повтор"] != 0) & (found["повтор"] != np.sign(round(truth["повтор"], 9)))
            for check in ("справка", "цепочка"):
                wrong |= gate & (found[check] != 0) & (found[check] != np.sign(round(truth[check], 9)))
                line.append(f"{check} ({truth[check]:+.2f}): " + ", ".join(f"{WORDS[check][sign]} {100 * ((found[check] == sign) & gate).mean():.1f} ({100 * (found[check] == sign)[gate].mean() if gate.any() else 0:.1f})" for sign in (1, -1)))
            add = solved["link"].mean(1) - solved["one"].mean(1) - solved["barelink"].mean(1) + solved["bareone"].mean(1)
            line.append(f"добавка справки после ворот завышена на {add[gate].mean() - truth['справка']:+.3f}" if gate.any() else "")
            print(f"  {name:46} | " + " | ".join(line) + f" | хоть один неверный вердикт {100 * wrong.mean():.1f}", flush=True)


if __name__ == "__main__":
    main()
