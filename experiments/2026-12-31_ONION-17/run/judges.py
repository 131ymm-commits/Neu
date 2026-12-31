"""Судья судьи: сколько порч ловят собственные проверки каждого куска — исправные и ослабленные переменами вида «судья».

judges.py ПРОГРАММА ДОГОВОРЫ-ПО-ОПРЕДЕЛЕНИЯМ ИТОГ.jsonl ЧАСТЬ ВСЕГО
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from changes import CHANGES, make
from rust_judge import recount
from rust_pieces import Program

ORIGINALS = ("gzip", "inflate", "tarhead", "tarwalk", "unpack")  # у кого образец живой


def weakened(change) -> list[str]:
    """Чьи проверки ослабила перемена."""
    place = Path(change.edits[0][0]).parts
    return [place[1]] if place[0] == "pieces" else list(ORIGINALS)


def recounts(program: Path) -> list[tuple]:
    """Что пересчитать: каждый кусок как есть и каждый ослабленный."""
    return [(None, piece) for piece in Program(program).cargo] + [(change, piece) for change in CHANGES if change.kind == "судья" for piece in weakened(change)]


def main() -> None:
    program, items, out, part, parts = sys.argv[1:]
    with open(out, "w") as file:
        for number, (change, piece) in enumerate(recounts(Path(program))):
            if number % int(parts) != int(part) - 1:
                continue
            place = Path("/scratch/judge")
            shutil.copytree(program, place / "program", ignore=shutil.ignore_patterns("target"))
            shutil.copytree(items, place / "items/contracts")
            if change:
                make(change, place / "program", place / "items")
            caught, every = recount(Program(place / "program"), piece)
            row = {"change": change.name if change else "", "piece": piece, "caught": caught, "all": every}
            print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
            print(row, flush=True)
            shutil.rmtree(place)
    print("готово", flush=True)


if __name__ == "__main__":
    main()
