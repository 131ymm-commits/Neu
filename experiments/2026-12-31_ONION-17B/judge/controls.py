"""Судья судьи. Программы самой GNU должны пройти свои таблицы, заглушки — почти ничего; готовые утилиты uutils — для сравнения.

controls.py ПАПКА_СТЕНДА ГОТОВЫЕ_UUTILS ИТОГ — случай остаётся, если GNU 9.7 прошла его дважды. В итог идут имена случаев и счёт, самих случаев там нет.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import referee
import table


def share(right: dict[str, dict[str, bool]], names: set[str], what: str) -> str:
    good = sum(right[name][what] for name in names)
    return f"{good}/{len(names)}"


def main() -> None:
    stand, ready, out = map(Path, sys.argv[1:4])
    everything = [json.loads(line) for line in (stand / "cases.jsonl").read_text().splitlines()]
    left_out = Counter((case["prog"], case["unsupported"].split(":")[0]) for case in everything if "unsupported" in case)
    programs = {"GNU": (stand / "gnu", "{}"), "GNU ещё раз": (stand / "gnu", "{}"), "uutils": (ready, "coreutils"),
                "true": (stand / "gnu", "true"), "false": (stand / "gnu", "false"), "cat": (stand / "gnu", "cat")}
    kept, rows = {}, []
    for prog, cases in sorted(table.load(stand / "cases.jsonl").items()):
        right = {who: table.families(cases, referee.ask(folder, path, cases)) for who, (folder, path) in programs.items()}
        names = set(right["GNU"])
        good = {name for name in names if right["GNU"][name]["full"] and right["GNU ещё раз"][name]["full"]}
        kept[prog] = sorted(good)
        row = {"утилита": prog, "случаев": len(names), "не берём": {kind: count for (whose, kind), count in left_out.items() if whose == prog}, "прошла GNU": len(good)}
        row |= {who: share(right[who], good, "main") for who in ("uutils", "true", "false", "cat")} | {"uutils со словами": share(right["uutils"], good, "full")}
        row["GNU не прошла"] = sorted(names - good)
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "kept.json").write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n")
    (out / "controls.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
