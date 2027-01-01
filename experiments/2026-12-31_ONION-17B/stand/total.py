"""Общий счётчик трат ONION-17B: сколько потратили все задания и влезает ли следующее. total.py ИМЯ_ЗАДАНИЯ — запускать из корня репозитория; код 1, если вместе вышло бы больше STOP.

Счётчик одного задания (purse.py) чужих трат не видит, поэтому чужое задание без записи о тратах — идущее сейчас или потерявшее записи — считается истраченным на весь свой LIMIT.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

STOP = 10.0  # долларов на весь опыт; больше — только по слову автора


def limit(job: Path) -> float:
    """Предел задания — строка LIMIT= в его скрипте."""
    return float(re.search(r"\bLIMIT=([0-9.]+)", job.read_text())[1])


def paid(path: Path) -> float:
    """Сколько потрачено по одной записи purse.json."""
    purse = json.loads(path.read_text())
    return max(purse["потрачено"], sum(row["цена"] for row in purse["строки"]))


def spent(root: Path) -> dict[str, float]:
    found = defaultdict(float)
    for path in sorted(root.glob("gha_out/onion17b_*/**/purse.json")):
        found[path.relative_to(root).parts[1]] += paid(path)
    return dict(found)


def main() -> None:
    name, root = sys.argv[1], Path(sys.argv[2] if len(sys.argv) > 2 else ".")
    jobs = {path.stem: path for path in sorted(root.glob("gha_par/onion17b_*.sh"))}
    asked, done = limit(jobs.pop(name)), spent(root)
    flying = {job: limit(path) for job, path in jobs.items() if job not in done}
    before = sum(done.values()) + sum(flying.values())
    fits = before + asked <= STOP + 1e-9
    print("потрачено", {job: round(dollars, 4) for job, dollars in done.items()}, "| без записи о тратах", flying, "| всего", round(before, 4), "| предел задания", asked, "| остановка", STOP, "|", "влезает" if fits else "НЕ ВЛЕЗАЕТ")
    sys.exit(not fits)


if __name__ == "__main__":
    main()
