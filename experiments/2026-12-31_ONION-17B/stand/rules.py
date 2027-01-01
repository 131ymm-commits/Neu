"""Правила §6 плана, записанные второй раз — по словам плана, а не по коду счёта. На случайных опытах обе записи обязаны ответить одинаково. Ни докера, ни моделей; код 1, если где-то разошлись."""
from __future__ import annotations

import random
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tally  # noqa: E402

STUDENT = {10: 2.262, 11: 2.228, 12: 2.201}         # двусторонние 95 % по числу программ


def edges(values: list[float]) -> tuple[float, float]:
    half = STUDENT[len(values)] * statistics.stdev(values) / len(values) ** 0.5
    return statistics.fmean(values) - half, statistics.fmean(values) + half


def plan(misses: list[tuple[float, float]], prices: list[tuple[float, float]], roads: list[tuple[float, float]], pieces: int) -> tuple[str, bool, bool, str]:
    """Пары «с базой, простая» по программам → приговор, провал, закрывается ли линия, слова таблицы."""
    if len(misses) < 10:
        return "не решено", False, False, "без нового слова автора денег не трачу"

    def times(pairs: list[tuple[float, float]]) -> float:
        return sum(ours for ours, _ in pairs) / sum(base for _, base in pairs)

    def over(pairs: list[tuple[float, float]], share: float) -> tuple[float, float]:
        return edges([ours - share * base for ours, base in pairs])

    gap, (low, high), by_road = statistics.fmean(ours - base for ours, base in misses), over(misses, 1), len(roads) >= 10
    righter = times(misses) <= 0.5 and high < 0 and times(prices) <= 1.25 and over(prices, 1.5)[1] < 0
    cheaper = by_road and times(roads) <= 2 / 3 and over(roads, 1)[1] < 0 and times(prices) <= 1.05 and gap <= 0.02 and high <= 0.06
    if righter or cheaper:
        word = "помогает база вместе с просьбой строить из готового" if pieces >= 8 else "выигрыш есть, но базе его не приписываю"
        return "да", False, False, word
    not_righter = over(misses, 0.5)[0] > 0 or over(prices, 1.25)[0] > 0
    not_cheaper = by_road and over(roads, 2 / 3)[0] > 0 or low > 0.02
    if not (not_righter and not_cheaper):
        return "не решено", False, False, "без нового слова автора денег не трачу"
    failed = gap >= 0 and (by_road and sum(ours - base for ours, base in roads) >= 0 or gap > 0.02)
    shut = failed and pieces >= 8 and sum(ours > 0 for ours, _ in roads) >= 10
    return "нет", failed, shut, "линия закрывается" if shut else "линия не закрывается: " + ("меньше чем у 10 программ" if pieces >= 8 else "кусков в программах мало") if failed else "назначенного выигрыша за эти деньги не видно"


def made(draw: random.Random) -> tuple[list, list, list, int]:
    count, (worse, dearer, longer), noise = draw.choice([9, 10, 11, 12, 12, 12]), [draw.choice([0.3, 0.45, 0.5, 0.62, 2 / 3, 0.8, 1, 1, 1.05, 1.2, 1.3]) for _ in range(3)], draw.choice([0.02, 0.08, 0.25])
    near = lambda value, by: max(value * by * (1 + draw.gauss(0, noise)), 0.0)
    misses = [(min(near(base, worse), 1.0), base) for base in (draw.uniform(0.05, 0.9) for _ in range(count))]
    prices = [(near(base, dearer), base) for base in (draw.uniform(0.15, 0.266) for _ in range(count))]
    roads = [(near(base, longer) + 1e-4, base) if draw.random() > 0.06 else (0.0, 0.0) for base in (draw.uniform(0.03, 0.15) for _ in range(count))]
    return misses, prices, [pair for pair in roads if draw.random() > draw.choice([0, 0, 0.1])], draw.randint(5, count)


def compared(many: int) -> tuple[int, Counter]:
    """Сколько раз разошлись и какие исходы встретились."""
    draw, seen, wrong = random.Random("ONION-17B/правила"), Counter(), 0
    for _ in range(many):
        misses, prices, roads, pieces = made(draw)
        said = plan(misses, prices, roads, pieces)
        found = tally.compare(*(tuple(map(list, zip(*pairs))) or ([], []) for pairs in (misses, prices, roads)))
        here = tally.verdict(found).partition(":")[0], tally.failure(found), tally.closed(found, pieces >= tally.USED), tally.ahead(found, pieces >= tally.USED)
        wrong += said[:3] != here[:3] or not here[3].startswith(said[3])
        seen[said[0], "провал" if said[1] else "", said[3]] += 1
    return wrong, seen


def main() -> None:
    wrong, seen = compared(20000)
    for what, count in sorted(seen.items()):
        print(count, *what)
    print("НЕ СОШЛОСЬ" if wrong or len(seen) < 7 else "сошлось ", f"план и счёт разошлись в {wrong} опытах из 20000, исходов встретилось {len(seen)}")
    sys.exit(bool(wrong or len(seen) < 7))


if __name__ == "__main__":
    main()
