"""Общий счётчик трат ONION-17B: сколько потратили все задания и влезает ли следующее. total.py ПРЕДЕЛ_ЗАДАНИЯ [gha_out] — код 1, если вместе вышло бы больше STOP.

Счётчик одного задания (purse.py) чужих трат не видит. Задание, чьи записи потеряны, считается истраченным на весь предел: lost.json {"имя": доллары}.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

STOP = 10.0  # долларов на весь опыт; больше — только по слову автора
LOST = Path(__file__).with_name("lost.json")


def spent(root: Path) -> dict[str, float]:
    found = defaultdict(float)
    for path in sorted(root.glob("onion17b_*/**/purse.json")):
        purse = json.loads(path.read_text())
        found[path.relative_to(root).parts[0]] += max(purse["потрачено"], sum(row["цена"] for row in purse["строки"]))
    for job, dollars in (json.loads(LOST.read_text()) if LOST.exists() else {}).items():
        found[job] = max(found[job], float(dollars))
    return dict(found)


def main() -> None:
    limit, jobs = float(sys.argv[1]), spent(Path(sys.argv[2] if len(sys.argv) > 2 else "gha_out"))
    before = sum(jobs.values())
    fits = before + limit <= STOP + 1e-9
    print("потрачено прежде", {job: round(dollars, 4) for job, dollars in jobs.items()}, "всего", round(before, 4), "| предел задания", limit, "| остановка", STOP, "|", "влезает" if fits else "НЕ ВЛЕЗАЕТ")
    sys.exit(not fits)


if __name__ == "__main__":
    main()
