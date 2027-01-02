"""СЛОН-01R: таблица соперников, мощность и деньги — до данных.

  turn_power.py [МИРОВ] [ПАПОК] [МИРОВ_БЕЗ_ВЫИГРЫША]

Миры собраны из настоящих папок. Пара «одна голова и группа» со справкой Claude Code берётся наугад из 42 папок архива ELEPHANT-01 вместе с обеими
мерами: решено ли и сколько точных итогов из шести. Выигрыш архива уменьшается так: у части папок ответы двух ветвей меняются местами.
Без справки — другой такой же набор, со своей частью. Цепочка — ещё один независимый набор ответов группы; её перевес — доля исправленных или испорченных папок.
Общей трудности у одной папки в разных обёртках в этих мирах нет.

Порядок — как в задании: вторая ступень идёт, только если прошёл повтор. Правило то же, что в анализе: на первых 30 мирах каждого вида итог
сверяется с turn_analyze.checks. Где выигрыш мал, ворота проходит редкий мир, поэтому таких миров больше.
Деньги: цены папок — из архива ELEPHANT-01 (со справкой) и первой пробы (без неё), по цене пакета; у цепочки со справкой цены нет,
берётся цена без справки, умноженная на то, во сколько раз справка удорожает группу. Два ответа архива, упёршиеся в прежний предел, считаются
дошедшими до нового, 200 тысяч токенов. Средние цены известны по 42 и 10 папкам, то есть неточно: поэтому в каждом мире сперва наугад берётся
такой же набор прежних папок, а из него — папки прогона.
"""
from __future__ import annotations

import json
import sys
from functools import cache
from math import log2, sqrt
from pathlib import Path

import numpy as np

import old
import elephant_analyze as A
from turn_analyze import SIX, checks, load, student, table
from turn_run import MOST

ALPHA = 0.05
LEFT, SPARE = 44 - 4.6430, 0.36                 # осталось после двух проб; запас на худшую цену последнего тяжёлого вызова
ARCHIVE = 0.875                                 # на 32 папках теста выигрыш 0,31, на всех 42 — 0,357: беру меньший
PILOT = "папки первой пробы"
CHUNK = 4000
# какая часть выигрыша 42 папок архива есть со справкой и без неё; насколько цепочка решает чаще группы со справкой и без неё
WORLDS = (
    ("как в архиве, справка ни при чём", ARCHIVE, ARCHIVE, 0.0, 0.0),
    ("выигрыш вдвое меньше, справка ни при чём", ARCHIVE / 2, ARCHIVE / 2, 0.0, 0.0),
    ("без справки выигрыш вдвое меньше", ARCHIVE, ARCHIVE / 2, 0.0, 0.0),
    ("без справки выигрыша нет", ARCHIVE, 0.0, 0.0, 0.0),
    ("без справки всё как в первой пробе", ARCHIVE, PILOT, 0.0, 0.0),
    ("выигрыш вдвое меньше, без справки нет", ARCHIVE / 2, 0.0, 0.0, 0.0),
    ("без справки выигрыш вдвое больше", ARCHIVE / 2, ARCHIVE, 0.0, 0.0),
    ("цепочка лучше группы на 0,1", ARCHIVE, ARCHIVE, 0.1, 0.1),
    ("цепочка хуже группы на 0,1", ARCHIVE, ARCHIVE, -0.1, -0.1),
    ("цепочка лучше группы на 0,15", ARCHIVE, ARCHIVE, 0.15, 0.15),
    ("без справки выигрыша нет, цепочка там лучше на 0,3", ARCHIVE, 0.0, 0.0, 0.3),
)
SMALL = tuple((f"выигрыш {gain:+.2f}, справка ни при чём", gain / 0.357, gain / 0.357, 0.0, 0.0) for gain in (0.0, 0.04, 0.07, 0.10))
assert len({name for name, *_ in WORLDS + SMALL}) == len(WORLDS + SMALL)
WORDS = {"повтор": {1: "да", -1: "наоборот", 0: "не решено"}, "без справки": {1: "да", -1: "наоборот", 0: "не решено"}, "справка": {1: "усиливает", -1: "ослабляет", 0: "не решено"},
         "цепочка": {1: "помогает", -1: "мешает", 0: "не решено"}}
LAST = ("без справки", "справка", "цепочка")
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


def extra(got: dict[str, np.ndarray], what: int) -> np.ndarray:
    """За папку: выигрыш группы со справкой минус её выигрыш без справки."""
    return (got["link"] - got["one"] - got["barelink"] + got["bareone"])[..., what]


def judge(got: dict[str, np.ndarray], what: int = EXACT) -> dict[str, np.ndarray]:
    """Итоги четырёх проверок сразу для всех миров: +1, −1 или 0 (не решено). got — {ветвь: миры × папки × меры}; what — мера «справки»."""
    y = {arm: part[..., Y] for arm, part in got.items()}
    sign, p = paired(y["link"], y["one"])
    rest = dict(zip(LAST, (paired(y["barelink"], y["bareone"]), student_p(extra(got, what)), student_p((y["turn"] - y["link"] + y["bareturn"] - y["barelink"]) / 2))))
    raw = np.stack([p for _, p in rest.values()])
    order = np.argsort(raw, axis=0, kind="stable")
    holm = np.empty_like(raw)
    np.put_along_axis(holm, order, np.maximum.accumulate(np.minimum(1.0, np.take_along_axis(raw, order, 0) * np.array([[3], [2], [1]])), axis=0), 0)
    return {"повтор": sign * (p < ALPHA)} | {name: sign * (row < ALPHA) for (name, (sign, _)), row in zip(rest.items(), holm)}


def old_folders() -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """Прежние папки: 42 пары архива; они же, если оборванные ответы одной головы верны; 10 троек первой пробы (без справки); цены папок по цене пакета."""
    plan = json.loads((Path(__file__).parent / "plan.json").read_text())["пилот"]
    before = {"one": {}, "link": {}}
    for place, span in (("test", "2001-2032"), ("pilot", plan["one"])):
        for arm, part in table({"one": span, "link": span}, A.load(str(old.OLD / place))[0], share=1.0)[0].items():
            before[arm] |= part
    bare = table(plan, load([old.REPO / "gha_out" / "elephant01r_pilot"])[0])[0]
    sides = lambda rows, arms: np.array([[[rows[arm][seed]["y"], rows[arm][seed]["exact"]] for arm in arms] for seed in sorted(rows[arms[0]])], float)
    price = {arm: np.array([part[seed]["цена"] / 2 for seed in sorted(part)]) for arm, part in [*before.items(), *((f"bare{arm}", bare[arm]) for arm in ("one", "link", "turn"))]}
    pairs = sides(before, ("one", "link"))
    whole, written = pairs.copy(), np.array([before["one"][seed]["выход"] for seed in sorted(before["one"])])
    cut = written >= 128_000
    whole[cut, 0] = (1, 6)
    price["one"][cut] += np.maximum(0, MOST["one"] - written[cut]) * 5 * 0.5e-6 / 2      # длинный вход — впятеро, пакет — вдвое дешевле
    return pairs, whole, sides(bare, ("one", "link", "turn")), price


def purse(price: dict[str, np.ndarray], worlds: int, count: int) -> None:
    """Сколько стоит весь прогон: сперва наугад набор прежних папок, из него — папки прогона."""
    rng = np.random.default_rng([20270102, count])
    first, every, guess = np.zeros(worlds), np.zeros(worlds), price["bareturn"].mean() * price["link"].mean() / price["barelink"].mean()
    for world in range(worlds):
        again = {"": rng.integers(len(price["one"]), size=len(price["one"])), "bare": rng.integers(len(price["bareone"]), size=len(price["bareone"]))}
        base = {arm: row[again["bare" if arm.startswith("bare") else ""]] for arm, row in price.items()}
        base["turn"] = base["bareturn"] * base["link"].mean() / base["barelink"].mean()
        paid = {arm: rng.choice(base[arm], count).sum() for arm in SIX}
        first[world], every[world] = paid["one"] + paid["link"], sum(paid.values())
    print("цена папки пакетом, долларов:", ", ".join(f"{arm} {guess if arm == 'turn' else price[arm].mean():.3f}" for arm in SIX), "(turn — прикидка)")
    print(f"папок {count}: первая ступень {first.mean():.2f} (95 % {np.quantile(first, 0.95):.2f}), обе {every.mean():.2f} (95 % {np.quantile(every, 0.95):.2f}, 99 % {np.quantile(every, 0.99):.2f}); "
          f"не хватит {LEFT:.2f} с запасом {SPARE}: {100 * (every > LEFT - SPARE).mean():.1f} % миров, недостача в них в середине {np.median(every[every > LEFT - SPARE]) - LEFT + SPARE:.2f}", flush=True)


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


def play(number: int, row: tuple, pairs: np.ndarray, trial: np.ndarray, worlds: int, count: int) -> None:
    """Одна строка таблицы."""
    name, kept, bare, chain, barechain = row
    gain, seen = (pairs[:, 1] - pairs[:, 0]).mean(0), []
    for chunk in range(0, worlds, CHUNK):
        rng, size = np.random.default_rng([20270101, number, count, chunk]), min(CHUNK, worlds - chunk)
        arms = side(rng, pairs, size, count, kept, chain)
        arms += list(np.moveaxis(trial[rng.integers(len(trial), size=(size, count))], 2, 0)) if bare == PILOT else side(rng, pairs, size, count, bare, barechain)
        got = dict(zip(SIX, arms))
        found = judge(got)
        for world in range(0 if chunk else min(30, size)):
            rows = checks({arm: {seed: {"y": int(y), "exact": int(whole)} for seed, (y, whole) in enumerate(got[arm][world])} for arm in SIX}, ALPHA)
            assert all(WORDS[check][int(found[check][world])] == rows[check]["итог"] for check in WORDS), (name, world)
        seen.append([*found.values(), judge(got, Y)["справка"], np.sign(extra(got, Y).mean(1)), (got["link"] - got["one"])[..., Y].mean(1), extra(got, EXACT).mean(1),
                     (got["turn"] - got["link"] + got["bareturn"] - got["barelink"])[..., Y].mean(1) / 2])
    *results, solved, way, first, more, line = (np.concatenate(part) for part in zip(*seen))
    found = dict(zip(WORDS, results))
    without = (trial[:, 1] - trial[:, 0]).mean(0) if bare == PILOT else bare * gain
    truth = {"повтор": kept * gain[Y], "без справки": without[Y], "справка": kept * gain[EXACT] - without[EXACT], "цепочка": (chain + (barechain if bare != PILOT else (trial[:, 2] - trial[:, 1]).mean(0)[Y])) / 2}
    wrong = {check: (found[check] != 0) & (found[check] != np.sign(round(truth[check], 9))) for check in WORDS}
    gate = found["повтор"] > 0
    part = lambda rows: 100 * rows[gate].mean() if gate.any() else 0.0
    print(f"  {name:50} | миров {worlds} | повтор ({truth['повтор']:+.2f}): да {100 * gate.mean():.1f}, наоборот {100 * (found['повтор'] < 0).mean():.2f} | из прошедших ворота: "
          + " | ".join(f"{check} ({truth[check]:+.2f}): {WORDS[check][1]} {part(found[check] > 0):.2f}, {WORDS[check][-1]} {part(found[check] < 0):.2f}" for check in LAST)
          + f" | ни «без справки», ни «справка» {part((found['без справки'] == 0) & (found['справка'] == 0)):.1f} | хоть одна из трёх неверна {part(wrong['без справки'] | wrong['справка'] | wrong['цепочка']):.1f}"
          + f" | завышены: повтор на {first[gate].mean() - truth['повтор']:+.3f}, справка на {more[gate].mean() - truth['справка']:+.3f}, цепочка на {line[gate].mean() - truth['цепочка']:+.3f}"
          + f" | будь «справка» по решённым: усиливает {part(solved > 0):.1f}, только она {part((solved > 0) & (found['справка'] <= 0)):.1f}, только по точным {part((solved <= 0) & (found['справка'] > 0)):.1f}"
          + f" | «усиливает», а по решённым знак не тот {part((found['справка'] > 0) & (way <= 0)):.1f}"
          + f" | ИЗ ВСЕХ прогонов неверный вердикт {100 * (wrong['повтор'] | gate & (wrong['без справки'] | wrong['справка'] | wrong['цепочка'])).mean():.1f}", flush=True)


def repeat(pairs: np.ndarray, whole: np.ndarray, worlds: int, count: int) -> None:
    """Мощность одного повтора: как она растёт с выигрышем и что будет, если два оборванных ответа архива на новом пределе станут верными."""
    gain = (pairs[:, 1] - pairs[:, 0])[:, Y].mean()
    seen = {}
    for number, (name, base, kept) in enumerate([*((f"{one:+.2f}", pairs, one / gain) for one in (0.0, 0.10, 0.15, 0.20, 0.25, 0.30)), ("как в архиве", pairs, ARCHIVE), ("как в архиве, но оборванные ответы верны", whole, ARCHIVE)]):
        rng, signs = np.random.default_rng([20270103, number, count]), []
        for _ in range(0, worlds, CHUNK):
            one, link, _ = side(rng, base, CHUNK, count, kept, 0.0)
            sign, p = paired(link[..., Y], one[..., Y])
            signs.append(sign * (p < ALPHA))
        signs = np.concatenate(signs)
        seen[name] = [float((signs == way).mean()) for way in (1, 0, -1)]
        print(f"повтор, выигрыш {name} ({kept * (base[:, 1] - base[:, 0])[:, Y].mean():+.3f}): да {100 * seen[name][0]:.1f}, не решено {100 * seen[name][1]:.1f}, наоборот {100 * seen[name][2]:.2f}")
    small, full = seen["+0.15"], seen["как в архиве"]
    print(f"вес опоры, бит: на наименьшем интересном выигрыше, +0,15: прошёл {log2(small[0] / 0.025):+.1f}, не решён {log2(small[1] / 0.975):+.1f}; на архивном: {log2(full[0] / 0.025):+.1f} и {log2(full[1] / 0.975):+.1f}")


def main() -> None:
    worlds, count, rare = (list(map(int, sys.argv[1:])) + [4000, 76, 20_000][len(sys.argv) - 1:])[:3]
    pairs, whole, trial, price = old_folders()
    purse(price, worlds, count)
    gain = (pairs[:, 1] - pairs[:, 0]).mean(0)
    print(f"архив, папок {len(pairs)}: группа минус одна голова — решено {gain[Y]:+.3f}, точных итогов {gain[EXACT]:+.3f}, с верными оборванными ответами {(whole[:, 1] - whole[:, 0]).mean(0)[Y]:+.3f}; "
          f"первая проба, папок {len(trial)}: {(trial[:, 1] - trial[:, 0]).mean(0).round(2).tolist()}, цепочка минус группа {(trial[:, 2] - trial[:, 1]).mean(0).round(2).tolist()}")
    repeat(pairs, whole, worlds, count)
    print(f"папок {count}; проценты миров, после ворот — доля от прошедших")
    for number, row in enumerate(SMALL + WORLDS):
        play(number, row, pairs, trial, rare if row in SMALL else worlds, count)


if __name__ == "__main__":
    main()
