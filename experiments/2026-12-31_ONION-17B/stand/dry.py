"""Сухой прогон без денег: заглушка пишет программы с известным приговором, а стенд обязан его вынести.

dry.py ПАПКА_СТЕНДА ГОТОВОЕ.json ИТОГ — печатает, что сошлось; код 1, если что-то нет.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "judge")]
import desk  # noqa: E402, F401
import bench  # noqa: E402
import referee  # noqa: E402
import table  # noqa: E402

THEIRS = ["fold", "paste", "comm", "uniq", "tac", "expand"]


def main() -> None:
    kit, kept, out = map(Path, sys.argv[1:4])
    choice = json.loads((HERE.parent / "choice.json").read_text())
    stand = bench.Stand(kit=kit, choice=choice, kept=json.loads(kept.read_text()), out=out, client=None, purse=None)
    every, wrong = choice["учимся"] + choice["проверка"], []

    def lead(scenario: str, on: list[str], arms: str) -> dict[str, dict]:
        folder = out / scenario
        subprocess.run([sys.executable, "-B", str(HERE / "lead.py"), "write", str(folder), "--kit", str(kit), "--kept", str(kept), "--limit", "50", "--on", ",".join(on), "--arms", arms, "--stub", scenario], check=True)
        return {path.parent.name: json.loads(path.read_text()) for path in folder.glob("*/run.json")}

    def must(good: bool, what: str) -> None:
        print("сошлось " if good else "НЕ СОШЛОСЬ", what, flush=True)
        if not good:
            wrong.append(what)

    # пустая программа — то же, что утилита true: приговор обязан совпасть случай в случай
    rows = lead("idle", every, "scratch")
    must(len(rows) == len(every), f"прогонов {len(rows)} из {len(every)}")
    for prog in every:
        closed = stand.sides(prog)[1]
        right = table.families(closed, referee.ask(kit / "gnu", "true", closed))
        row = rows[f"{prog}-scratch-1"]
        must(row["верно"]["закрытые"] == sum(mark["main"] for mark in right.values()) and row["случаев"]["закрытые"] == len(right), f"{prog}: пустая программа как true, {row['верно']['закрытые']} из {len(right)}")
    # готовая утилита uutils: пройти обязана всё
    for who, row in lead("theirs", THEIRS, "crates").items():
        must(row["собралась"] and row["верно"] == row["случаев"], f"{who}: готовая uutils, {row['верно']} из {row['случаев']}, со словами {row['верно со словами']}, {row.get('сборка', '')[-600:]}")
    # выученные примеры: открытые проходят, закрытые нет
    for who, row in lead("learnt", ["cut", "expr", "basename"], "scratch").items():
        must(row["верно"]["открытые"] >= 0.7 * row["случаев"]["открытые"] and row["верно"]["закрытые"] <= 0.4 * row["случаев"]["закрытые"], f"{who}: выучены примеры, открытых {row['верно']['открытые']}/{row['случаев']['открытые']}, закрытых {row['верно']['закрытые']}/{row['случаев']['закрытые']}")
    for who, row in lead("broken", ["wc"], "scratch").items():
        must(not row["собралась"] and not row["верно"]["закрытые"], f"{who}: не собирается — промах во всём")
    lead("cat", choice["учимся"], "scratch")
    lead("spy", ["base32", "sort"], "scratch,crates")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
