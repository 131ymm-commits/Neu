"""СЛОН-01R: таблица соперников и мощность — какой итог даст каждая проверка, если мир устроен так-то, и как часто семья проверок ошибается.

  turn_power.py [МИРОВ] [ПАПОК …]

Папка в ветви решена, если сумма её общей трудности (доля rho дисперсии, одна на все ветви) и своего шума ниже порога, дающего нужную долю.
Правило вердикта — то же, что в анализе: на первых 40 мирах каждого вида итог сверяется с turn_analyze.verdicts.
"""
from __future__ import annotations

import sys
from functools import cache
from math import sqrt
from statistics import NormalDist

import numpy as np

import old  # noqa: F401
import elephant_analyze as A
from turn_analyze import student, verdicts

ARMS = ("one", "link", "parts")
ALPHA = 0.05
# доли решённых: одна голова, папка вперемешку; группа; одна голова, папка разложена; rho — общая трудность папок
WORLDS = (
    ("всё дала раскладка", (0.53, 0.84, 0.84), 0.0),
    ("всё дала раскладка, трудное трудно всем", (0.53, 0.84, 0.84), 0.4),
    ("почти всё дала раскладка", (0.53, 0.84, 0.78), 0.0),
    ("поровну", (0.53, 0.84, 0.685), 0.0),
    ("поровну, трудное трудно всем", (0.53, 0.84, 0.685), 0.4),
    ("почти всё дали отдельные чтения", (0.53, 0.84, 0.59), 0.0),
    ("всё дали отдельные чтения", (0.53, 0.84, 0.53), 0.0),
    ("всё дали чтения, трудное трудно всем", (0.53, 0.84, 0.53), 0.4),
    ("раскладка мешает", (0.53, 0.84, 0.40), 0.0),
    ("одна голова с раскладкой лучше группы", (0.53, 0.84, 0.94), 0.0),
    ("выигрыш вдвое меньше, дала раскладка", (0.62, 0.78, 0.78), 0.0),
    ("выигрыш вдвое меньше, дали чтения", (0.62, 0.78, 0.62), 0.0),
    ("одна голова почти всегда мимо, поровну", (0.10, 0.90, 0.50), 0.0),
    ("выигрыша нет ни у кого", (0.65, 0.65, 0.65), 0.0),
    ("у группы выигрыша нет, помогает раскладка", (0.65, 0.65, 0.85), 0.0),
    # соперник решает столько же, сколько одна голова там, где она в архиве не бросила считать: 12 папок из 19
    ("просьба только отучила бросать", (0.53, 0.84, 0.63), 0.0),
    ("отучила бросать, трудное трудно всем", (0.53, 0.84, 0.63), 0.4),
)
assert len({name for name, *_ in WORLDS}) == len(WORLDS)
WORDS = {"повтор": {1: "да", -1: "наоборот", 0: "не решено"}, "чей выигрыш": {1: "раскладка", -1: "отдельные чтения", 0: "не решено"},
         "добавляют отдельные чтения": {1: "да", -1: "наоборот", 0: "не решено"}, "помогает раскладка": {1: "да", -1: "наоборот", 0: "не решено"}}


@cache
def exact(better: int, worse: int) -> float:
    return A.mcnemar(better, worse)


def threshold(alpha: float, free: int) -> float:
    low, high = 1.0, 40.0
    for _ in range(50):
        low, high = ((low + high) / 2, high) if student((low + high) / 2, free) > alpha else (low, (low + high) / 2)
    return high


def judge(solved: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Итоги четырёх проверок сразу для всех миров: +1, −1 или 0 (не решено)."""
    def paired(a, b):
        up, down = (a & ~b).sum(1), (b & ~a).sum(1)
        return np.sign(up - down) * (np.array([exact(int(x), int(y)) for x, y in zip(up, down)]) < ALPHA)

    count = solved["one"].shape[1]
    gain = solved["parts"] - (solved["link"].astype(float) + solved["one"]) / 2
    wide = gain.std(1, ddof=1) / sqrt(count)
    t = np.divide(gain.mean(1), wide, out=np.zeros(len(gain)), where=wide > 0)
    return {"повтор": paired(solved["link"], solved["one"]), "чей выигрыш": np.sign(t) * (np.abs(t) > threshold(ALPHA, count - 1)),
            "добавляют отдельные чтения": paired(solved["link"], solved["parts"]), "помогает раскладка": paired(solved["parts"], solved["one"])}


def main() -> None:
    worlds, sizes = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, list(map(int, sys.argv[2:])) or [70, 84, 94]
    for count in sizes:
        print(f"== папок {count}, миров {worlds}; проценты миров. Вторая, третья и четвёртая проверки — вердикты только там, где повтор прошёл")
        for number, (name, shares, rho) in enumerate(WORLDS):
            rng = np.random.default_rng([20270101, number, count])
            hard = rng.standard_normal((worlds, count, 1)) * sqrt(rho) + rng.standard_normal((worlds, count, 3)) * sqrt(1 - rho)
            solved = dict(zip(ARMS, np.moveaxis(hard < [NormalDist().inv_cdf(share) for share in shares], 2, 0)))
            found = judge(solved)
            for world in range(min(40, worlds)):
                rows = verdicts({arm: {seed: {"y": int(y)} for seed, y in enumerate(solved[arm][world])} for arm in ARMS}, ALPHA)
                assert all(WORDS[check][int(found[check][world])] == rows[check]["итог"] for check in WORDS), (name, world)
            one, link, parts = shares
            truth = {"повтор": np.sign(round(link - one, 9)), "чей выигрыш": np.sign(round(parts - (link + one) / 2, 9)), "добавляют отдельные чтения": np.sign(round(link - parts, 9)), "помогает раскладка": np.sign(round(parts - one, 9))}
            line, wrong = [], np.zeros(worlds, bool)
            for check, names in WORDS.items():
                live = np.ones(worlds, bool) if check == "повтор" else found["повтор"] > 0
                wrong |= live & (found[check] != 0) & (found[check] != truth[check])
                line.append(f"{check}: " + ", ".join(f"{names[sign]} {100 * ((found[check] == sign) & live).sum() / worlds:.1f}" for sign in (1, -1)))
            dark = (found["повтор"] > 0) & (found["чей выигрыш"] == 0)
            line.append("вторая не решена " + f"{100 * dark.mean():.1f}, из них третья «да» {100 * (dark & (found['добавляют отдельные чтения'] > 0)).mean():.1f}, четвёртая «да» {100 * (dark & (found['помогает раскладка'] > 0)).mean():.1f}")
            print(f"  {name:42} | " + " | ".join(line) + f" | хоть один неверный вердикт {100 * wrong.mean():.1f}", flush=True)


if __name__ == "__main__":
    main()
