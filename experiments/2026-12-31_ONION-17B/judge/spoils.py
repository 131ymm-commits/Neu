"""Насколько зорки случаи GNU: порчи готовых утилит uutils против закрытых и против открытых случаев.

spoils.py ПАПКА_СТЕНДА ГОТОВОЕ.json ПОРЧИ ИТОГ.json — случаи, которых исправная uutils не проходит, в счёт не идут
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import referee
import table

WHOLE = 40  # секунд на порчу: зависшая — замечена


def noticed(folder: Path, prog: str, sides: dict[str, list[dict]]) -> dict[str, bool]:
    got = referee.ask(folder, prog, [case for cases in sides.values() for case in cases], WHOLE)
    return {side: not all(mark["main"] for mark in table.families(cases, got).values()) for side, cases in sides.items()}


def main() -> None:
    stand, kept, spoils, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]), Path(sys.argv[4])
    every, found = table.load(stand / "cases.jsonl"), {}
    for folder in sorted(path for path in spoils.iterdir() if path.is_dir()):
        prog = folder.name
        cases = [case for case in every[prog] if case["family"] in set(kept[prog])]
        right = table.families(cases, referee.ask(folder / "whole", prog, cases))
        sides = {side: [case for case in part if right[case["family"]]["main"]] for side, part in zip(("открытые", "закрытые"), table.split(prog, cases, 10))}
        listed = json.loads((folder / "list.json").read_text())
        rows = [{"порча": row["порча"]} | noticed(folder / f"{number:02}", prog, sides) for number, row in enumerate(listed["порчи"]) if row["собралась"]]
        found[prog] = {"мест": listed["всего"], "случаев": {side: len({case["family"] for case in part}) for side, part in sides.items()}, "порч": len(rows),
                       "заметили закрытые": sum(row["закрытые"] for row in rows), "заметили открытые": sum(row["открытые"] for row in rows),
                       "только открытые": sum(row["открытые"] and not row["закрытые"] for row in rows), "не заметил никто": [row["порча"] for row in rows if not row["открытые"] and not row["закрытые"]]}
        print(prog, json.dumps({name: value for name, value in found[prog].items() if name != "не заметил никто"}, ensure_ascii=False), flush=True)
    out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
