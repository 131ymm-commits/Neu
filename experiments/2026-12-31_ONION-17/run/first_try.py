"""Что подставила дрожь в первой попытке: её семь частей против повтора. Задним числом (PLAN.md, §11).

first_try.py СТАРЫЕ НОВЫЕ ОТВЕТ.json — папки, где лежат mutants.jsonl
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from analyze import piece_of_file
from checks import piece_of


def rows(folder: Path) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {}
    for path in sorted(folder.rglob("mutants.jsonl")):
        for row in map(json.loads, path.read_text().splitlines()):
            if "number" in row:
                found.setdefault(row["number"], []).append(row)
    return found


def read(row: dict) -> dict:
    """Что из строки идёт в итог: кто назвал сломанную программу исправной и пропустил ли порчу сам кусок."""
    failed = set(row["failed"])
    own = any(piece_of(check) == piece_of_file(row["file"]) for check in failed)
    return {"обманули": sorted(who for who, said in row["answers"].items() if failed and not failed & set(said["checks"])),
            "пропустил сам кусок": bool(failed or row["changed"]) and not own}


def main() -> None:
    old, new, told = map(Path, sys.argv[1:])
    was, now = rows(old), rows(new)
    extra, lost, other = [], [], []
    for number, copies in sorted(was.items()):
        sure = now[number][0]
        for row in copies:
            if row["built"] != sure["built"]:
                other.append(row["name"])
            elif row["built"]:
                extra += [[row["name"], check] for check in sorted(set(row["failed"]) - set(sure["failed"]))]
                lost += [[row["name"], check] for check in sorted(set(sure["failed"]) - set(row["failed"]))]
                if read(row) != read(sure) or row["changed"] != sure["changed"]:
                    other.append(row["name"])
    said = {"порч в первой попытке": len(was), "упало только в первой": extra, "упало только в повторе": lost, "вывод о порче другой": other}
    told.write_text(json.dumps(said, ensure_ascii=False, indent=1))
    print({key: value if isinstance(value, int) else len(value) for key, value in said.items()})


if __name__ == "__main__":
    main()
