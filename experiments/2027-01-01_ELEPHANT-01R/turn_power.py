"""СЛОН-01R: таблица соперников, мощность и деньги — до данных.

  turn_power.py [МИРОВ] [ПАПОК …]

Миры собраны из настоящих папок. Пара «одна голова и группа» со справкой Claude Code берётся наугад из 42 папок архива ELEPHANT-01 вместе с обеими
мерами: решено ли и сколько точных итогов из шести. Выигрыш архива уменьшается так: у части папок ответы двух ветвей меняются местами.
Без справки — другой такой же набор, со своей частью. Цепочка — ещё один независимый набор ответов группы; её перевес — доля исправленных или испорченных папок.
Общей трудности у одной папки в разных обёртках в этих мирах нет.

Порядок — как в задании: вторая ступень идёт, только если прошёл повтор. Правило то же, что в анализе: на первых 30 мирах каждого вида итог
сверяется с turn_analyze.checks.
Деньги: цены папок — из архива ELEPHANT-01 (со справкой) и первой пробы (без неё), по цене пакета; у цепочки со справкой цены нет,
берётся цена без справки, умноженная на то, во сколько раз справка удорожает группу.
"""
from __future__ import annotations

import json
import sys
from functools import cache
from math import sqrt
from pathlib import Path
from statistics import mean

import numpy as np

import old
import elephant_analyze as A
from turn_analyze import SIX, checks, load, student, table

ALPHA = 0.05
LEFT, SPARE = 44 - 4.6430, 0.36                 # осталось после двух проб; запас на худшую цену последнего тяжёлого вызова
ARCHIVE = 0.875                                 # на 32 папках теста выигрыш 0,31, на всех 42 — 0,357: беру меньший
PILOT = "папки первой пробы"
# какая часть выигрыша 42 папок архива есть со справкой и без неё; насколько цепочка решает чаще группы со справкой и без неё
WORLDS = (
    ("выигрыша нет, справка ни при чём", 0.0, 0.0, 0.0, 0.0),
    ("как в архиве, справка ни при чём", ARCHIVE, ARCHIVE, 0.0, 0.0),
    ("выигрыш вдвое меньше, справка ни при чём", ARCHIVE / 2, ARCHIVE / 2, 0.0, 0.0),
    ("без справки выигрыш вдвое меньше", ARCHIVE, ARCHIVE / 2, 0.0, 0.0),
    ("без справки выигрыша нет", ARCHIVE, 0.0, 0.0, 0.0),
    ("без справки всё как в первой пробе", ARCHIVE, PILOT, 0.0, 0.0),
    ("выигрыш вдвое меньше, без справки нет", ARCHIVE / 2, 0.0, 0.0, 0.0),
    ("без справки выигрыш вдвое больше", ARCHIVE / 2, ARCHIVE, 0.0, 0.0),
    ("цепочка лучше группы на 0,1", ARCHIVE, ARCHIVE, 0.1, 0.1),
    ("цепочка хуже группы на 0,1", ARCHIVE, ARCHIVE, -0.1, -0.1),
    ("без справки выигрыша нет, цепочка там лучше на 0,3", ARCHIVE, 0.0, 0.0, 0.3),
)
assert len({name for name, *_ in WORLDS}) == len(WORLDS)
WORDS = {"повтор": {1: "да", -1: "наоборот", 0: "не решено"}, "без справки": {1: "да", -1: "наоборот", 0: "не решено"}, "справка": {1: "усиливает", -1: "ослабляет", 0: "не решено"},
         "цепочка": {1: "помогает", -1: "мешает", 0: "не решено"}}
Y, EXACT = 0, 1


@cache
def exact(better: int, worse: int) -> float:
    return A.mcnemar(better, worse)


def paired(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    up, down = (a > b).sum(1), (b > a).sum(1)
    return np.sign(up - down), np.array([exact(int(x), int(y)) for x, y in zip(up, down)])


def student_p(gain: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Знак среднего и p по Стьюденту сразу для всех миров; p — по таблице из той же функции, что в анализе."""
    count = gain.shape[1]
    wide = gain.std(1, ddof=1) / sqrt(count)
    t = np.divide(gain.mean(1), wide, out=np.where(gain.mean(1) == 0, 0.0, 50.0), where=wide > 0)
    grid = np.linspace(0, 12, 2401)
    return np.sign(gain.mean(1)), np.interp(np.abs(t), grid, [student(float(x), count - 1) for x in grid])


def judge(got: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Итоги четырёх проверок сразу для всех миров: +1, −1 или 0 (не решено). got — {ветвь: миры × папки × меры}."""
    y, whole = {arm: part[..., Y] for arm, part in got.items()}, {arm: part[..., EXACT] for arm, part in got.items()}
    sign, p = paired(y["link"], y["one"])
    rest = {"без справки": paired(y["barelink"], y["bareone"]), "справка": student_p(whole["link"] - whole["one"] - whole["barelink"] + whole["bareone"]),
            "цепочка": student_p((y["turn"] - y["link"] + y["bareturn"] - y["barelink"]) / 2)}
    raw = np.stack([p for _, p in rest.values()])
    order = np.argsort(raw, axis=0, kind="stable")
    holm = np.empty_like(raw)
    np.put_along_axis(holm, order, np.maximum.accumulate(np.minimum(1.0, np.take_along_axis(raw, order, 0) * np.array([[3], [2], [1]])), axis=0), 0)
    return {"повтор": sign * (p < ALPHA)} | {name: sign * (row < ALPHA) for (name, (sign, _)), row in zip(rest.items(), holm)}


def old_folders() -> tuple[np.ndarray, np.ndarray, dict[str, list[float]]]:
    """Прежние папки: 42 пары архива, 10 троек первой пробы (без справки) и цены папок по цене пакета."""
    plan = json.loads((Path(__file__).parent / "plan.json").read_text())["пилот"]
    before = {"one": {}, "link": {}}
    for place, span in (("test", "2001-2032"), ("pilot", plan["one"])):
        for arm, part in table({"one": span, "link": span}, A.load(str(old.OLD / place))[0], share=1.0)[0].items():
            before[arm] |= part
    bare = table(plan, load([old.REPO / "gha_out" / "elephant01r_pilot"])[0])[0]
    sides = lambda rows, arms: np.array([[[rows[arm][seed]["y"], rows[arm][seed]["exact"]] for arm in arms] for seed in sorted(rows[arms[0]])], float)
    price = {arm: [one["цена"] / 2 for one in part.values()] for arm, part in before.items()} | {f"bare{arm}": [one["цена"] / 2 for one in bare[arm].values()] for arm in ("one", "link", "turn")}
    price["turn"] = [one * mean(price["link"]) / mean(price["barelink"]) for one in price["bareturn"]]
    return sides(before, ("one", "link")), sides(bare, ("one", "link", "turn")), price


def purse(price: dict[str, list[float]], worlds: int, sizes: list[int]) -> None:
    """Сколько стоит весь прогон: папки берутся наугад из прежних."""
    print("цена папки пакетом, долларов:", ", ".join(f"{arm} {mean(price[arm]):.3f}" for arm in SIX), f"| папок в основе: {[len(price[arm]) for arm in SIX]}")
    for count in sizes:
        rng = np.random.default_rng([20270102, count])
        paid = {arm: rng.choice(price[arm], (worlds, count)).sum(1) for arm in SIX}
        first, every = paid["one"] + paid["link"], sum(paid.values())
        print(f"папок {count}: первая ступень {first.mean():.2f} (95 % {np.quantile(first, 0.95):.2f}), обе {every.mean():.2f} (95 % {np.quantile(every, 0.95):.2f}, 99 % {np.quantile(every, 0.99):.2f}); "
              f"не хватит {LEFT:.2f} с запасом {SPARE}: {100 * (every > LEFT - SPARE).mean():.1f} % миров", flush=True)


def side(rng, pairs: np.ndarray, worlds: int, count: int, kept: float, better: float) -> list[np.ndarray]:
    """Три ветви одной обёртки: одна голова, группа, цепочка."""
    def draw() -> np.ndarray:
        got = pairs[rng.integers(len(pairs), size=(worlds, count))]
        swapped = rng.random((worlds, count)) < (1 - kept) / 2
        got[swapped] = got[swapped][:, ::-1]
        return got
    both, chain = draw(), draw()[:, :, 1]
    solved = (pairs[:, :, Y].mean() + kept * (pairs[:, 1, Y] - pairs[:, 0, Y]).mean() / 2)
    luck = rng.random((worlds, count))
    if better > 0:
        chain[..., Y] = np.maximum(chain[..., Y], luck < better / (1 - solved))
    elif better < 0:
        chain[..., Y] *= luck >= -better / solved
    return [both[:, :, 0], both[:, :, 1], chain]


def main() -> None:
    worlds, sizes = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, list(map(int, sys.argv[2:])) or [72, 76, 80]
    pairs, trial, price = old_folders()
    purse(price, worlds, sizes)
    gain = (pairs[:, 1] - pairs[:, 0]).mean(0)
    print(f"архив, папок {len(pairs)}: группа минус одна голова — решено {gain[Y]:+.3f}, точных итогов {gain[EXACT]:+.3f}; первая проба, папок {len(trial)}: {(trial[:, 1] - trial[:, 0]).mean(0).round(2).tolist()}, цепочка минус группа {(trial[:, 2] - trial[:, 1]).mean(0).round(2).tolist()}")
    for count in sizes:
        print(f"== папок {count}, миров {worlds}; проценты миров. Проверки после повтора — вердикты только там, где он прошёл; в скобках — доля от этих миров")
        for number, (name, kept, bare, chain, barechain) in enumerate(WORLDS):
            rng = np.random.default_rng([20270101, number, count])
            arms = side(rng, pairs, worlds, count, kept, chain)
            arms += list(np.moveaxis(trial[rng.integers(len(trial), size=(worlds, count))], 2, 0)) if bare == PILOT else side(rng, pairs, worlds, count, bare, barechain)
            got = dict(zip(SIX, arms))
            found = judge(got)
            for world in range(min(30, worlds)):
                rows = checks({arm: {seed: {"y": int(y), "exact": int(whole)} for seed, (y, whole) in enumerate(got[arm][world])} for arm in SIX}, ALPHA)
                assert all(WORDS[check][int(found[check][world])] == rows[check]["итог"] for check in WORDS), (name, world)
            bare, barechain = ((trial[:, 1] - trial[:, 0]).mean(0)[Y] / gain[Y], (trial[:, 2] - trial[:, 1]).mean(0)[Y]) if bare == PILOT else (bare, barechain)
            change = kept * gain[EXACT] - (gain[EXACT] * bare if number != 5 else (trial[:, 1] - trial[:, 0]).mean(0)[EXACT])
            truth = {"повтор": kept * gain[Y], "без справки": bare * gain[Y], "справка": change, "цепочка": (chain + barechain) / 2}
            gate = found["повтор"] > 0
            line, wrong = [f"повтор ({truth['повтор']:+.2f}): да {100 * gate.mean():.1f}, наоборот {100 * (found['повтор'] < 0).mean():.1f}"], (found["повтор"] != 0) & (found["повтор"] != np.sign(round(truth["повтор"], 9)))
            for check in ("без справки", "справка", "цепочка"):
                wrong |= gate & (found[check] != 0) & (found[check] != np.sign(round(truth[check], 9)))
                line.append(f"{check} ({truth[check]:+.2f}): " + ", ".join(f"{WORDS[check][sign]} {100 * ((found[check] == sign) & gate).mean():.1f} ({100 * (found[check] == sign)[gate].mean() if gate.any() else 0:.1f})" for sign in (1, -1)))
            silent = gate & (found["без справки"] == 0) & (found["справка"] == 0)
            line.append(f"ни «без справки», ни «справка» не решены {100 * silent[gate].mean() if gate.any() else 0:.1f} % от прошедших ворота")
            over = [(got["link"] - got["one"] - sign * (got["barelink"] - got["bareone"]))[gate].mean((0, 1)) for sign in (0, 1)]
            line.append(f"после ворот завышены: повтор на {over[0][Y] - truth['повтор']:+.3f}, справка на {over[1][EXACT] - truth['справка']:+.3f}")
            print(f"  {name:50} | " + " | ".join(line) + f" | хоть один неверный вердикт {100 * wrong.mean():.1f}", flush=True)


if __name__ == "__main__":
    main()
