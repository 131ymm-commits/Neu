"""Порог остановки: чего ждать от «двух из четырёх» и от «трёх из четырёх». Данных опыта здесь нет, только два моих ожидания из PREREG, §9.

Доля программ, где куски окажутся в деле, неизвестна; считаю её случайной, Beta(a, b). a и b подобраны так, чтобы при пороге 2 остановка не сработала с вероятностью GO, а восемь программ с кусками набралось бы после этого с вероятностью ENOUGH.
"""
from __future__ import annotations

from math import comb, exp, lgamma

GO, ENOUGH = 0.60, 0.45          # О11 и О8
FIRST, REST, USED = 4, 8, 8


def chance(hits: int, misses: int, a: float, b: float) -> float:
    """Вероятность ровно такого порядка удач и неудач, если доля удач — Beta(a, b)."""
    return exp(lgamma(hits + a) + lgamma(misses + b) - lgamma(hits + misses + a + b) - lgamma(a) - lgamma(b) + lgamma(a + b))


def outcome(least: int, a: float, b: float) -> tuple[float, float]:
    """Дойдём до конца; дойдём, и куски будут хотя бы у USED программ."""
    return (sum(comb(FIRST, k) * chance(k, FIRST - k, a, b) for k in range(least, FIRST + 1)),
            sum(comb(FIRST, k) * comb(REST, m) * chance(k + m, FIRST + REST - k - m, a, b) for k in range(least, FIRST + 1) for m in range(REST + 1) if k + m >= USED))


def gap(a: float, b: float) -> float:
    whole, told = outcome(2, a, b)
    return (whole - GO) ** 2 + (told / whole - ENOUGH) ** 2


if __name__ == "__main__":
    a, b = min(((x / 50, y / 50) for x in range(5, 400) for y in range(5, 400)), key=lambda pair: gap(*pair))
    print(f"Beta({a:.2f}, {b:.2f})")
    for least in (2, 3):
        whole, told = outcome(least, a, b)
        print(f"порог {least} из {FIRST}: дойдём до конца {whole:.2f}, приговор будет о самой базе {told:.2f}, дойдём зря {whole - told:.2f}")
