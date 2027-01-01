"""СЛОН-01R: таблица соперников и мощность — какой итог даст каждая проверка, если мир устроен так-то.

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

ARMS = ("one", "link", "turn-link", "turn-order")
ALPHA = 0.05
# доли решённых: одна голова со всей папкой, группа, по очереди по отделам, по очереди по номерам; rho — общая трудность папок
WORLDS = {
    "дело в разрезе, доли как в архиве": ((0.53, 0.84, 0.84, 0.53), 0.0),
    "  трудные папки трудны всем": ((0.53, 0.84, 0.84, 0.53), 0.4),
    "  по очереди чуть хуже группы": ((0.53, 0.84, 0.78, 0.53), 0.0),
    "  выигрыш группы вдвое меньше": ((0.62, 0.78, 0.78, 0.53), 0.0),
    "дело в группе": ((0.53, 0.84, 0.53, 0.35), 0.0),
    "  дело в группе, трудные папки трудны всем": ((0.53, 0.84, 0.53, 0.35), 0.4),
    "половина выигрыша от группы": ((0.53, 0.84, 0.685, 0.45), 0.0),
    "  половина, трудные папки трудны всем": ((0.53, 0.84, 0.685, 0.45), 0.4),
    "  половина, одна голова почти всегда мимо": ((0.10, 0.90, 0.50, 0.10), 0.0),
    "по очереди лучше группы, и вслепую тоже": ((0.53, 0.84, 0.94, 0.75), 0.0),
    "выигрыша нет ни у кого": ((0.65, 0.65, 0.65, 0.65), 0.0),
}


@cache
def exact(better: int, worse: int) -> float:
    return A.mcnemar(better, worse)


def threshold(alpha: float, free: int) -> float:
    low, high = 1.0, 40.0
    for _ in range(50):
        low, high = ((low + high) / 2, high) if student((low + high) / 2, free) > alpha else (low, (low + high) / 2)
    return high


def judge(solved: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Итоги трёх проверок сразу для всех миров: +1, −1 или 0 (не решено)."""
    def paired(a, b):
        up, down = (a & ~b).sum(1), (b & ~a).sum(1)
        return np.sign(up - down), np.array([exact(int(x), int(y)) for x, y in zip(up, down)])

    count = solved["one"].shape[1]
    first, first_p = paired(solved["link"], solved["one"])
    extra, extra_p = paired(solved["link"], solved["turn-link"])
    alone, alone_p = paired(solved["turn-order"], solved["one"])
    gain = solved["turn-link"] - (solved["link"].astype(float) + solved["one"]) / 2
    wide = gain.std(1, ddof=1) / sqrt(count)
    t = np.divide(gain.mean(1), wide, out=np.zeros(len(gain)), where=wide > 0)
    return {"повтор": first * (first_p < ALPHA), "чей выигрыш": np.sign(t) * (np.abs(t) > threshold(ALPHA, count - 1)), "добавляет группа": extra * (extra_p < ALPHA), "без связей": alone * (alone_p < ALPHA)}


def main() -> None:
    worlds, sizes = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, list(map(int, sys.argv[2:])) or [60, 75, 90]
    words = {"повтор": {1: "да", -1: "наоборот", 0: "не решено"}, "чей выигрыш": {1: "разрез", -1: "группа", 0: "не решено"}, "добавляет группа": {1: "да", -1: "наоборот", 0: "не решено"},
             "без связей": {1: "лучше одной головы", -1: "хуже одной головы", 0: "не решено"}}
    for count in sizes:
        print(f"== папок {count}, миров {worlds}; проценты миров. «Чей выигрыш» и «добавляет группа» — вердикты только там, где повтор прошёл")
        for number, (name, (shares, rho)) in enumerate(WORLDS.items()):
            rng = np.random.default_rng([20270101, number, count])
            hard = rng.standard_normal((worlds, count, 1)) * sqrt(rho) + rng.standard_normal((worlds, count, 4)) * sqrt(1 - rho)
            solved = dict(zip(ARMS, np.moveaxis(hard < [NormalDist().inv_cdf(share) for share in shares], 2, 0)))
            found = judge(solved)
            for world in range(min(40, worlds)):
                rows = verdicts({arm: {seed: {"y": int(y)} for seed, y in enumerate(solved[arm][world])} for arm in ARMS}, ALPHA)
                assert all(words[check][int(found[check][world])] == rows[check]["итог"] for check in words), (name, world)
            line = []
            for check, names in words.items():
                live = found["повтор"] > 0 if check in ("чей выигрыш", "добавляет группа") else np.ones(worlds, bool)
                line.append(f"{check}: " + ", ".join(f"{names[sign]} {100 * ((found[check] == sign) & live).sum() / worlds:.1f}" for sign in (1, -1)))
            edge = shares[2] - (shares[0] + shares[1]) / 2
            print(f"  {name:45} d = {edge:+.3f} | " + " | ".join(line), flush=True)


if __name__ == "__main__":
    main()
