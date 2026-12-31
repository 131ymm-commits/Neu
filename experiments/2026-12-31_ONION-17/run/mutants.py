"""Порчи: каждую правку cargo-mutants внести, прогнать все проверки и спросить каждый инструмент, что он повторил бы.

mutants.py ПРОГРАММА ДОГОВОРЫ-ПО-ОПРЕДЕЛЕНИЯМ ИТОГ.jsonl ЧАСТЬ ВСЕГО
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from corpus import Corpus
from rust_source import places
from stand import Stand, must, sh


def listed(stand: Stand) -> list[dict]:
    """Все порчи программы по порядку; имя порчи — «файл:строка:столбец: что сделано»."""
    return json.loads(must(sh("cargo", "mutants", "--list", "--json", "--diff", cwd=stand.home))) + numbers(stand.home)


def numbers(program: Path) -> list[dict]:
    """Порчи, которых у cargo-mutants нет: каждое число в постоянных и таблицах вне функций увеличить на единицу."""
    found = []
    for path in sorted(program.glob("pieces/*/src/*.rs")):
        source, name = path.read_text(), str(path.relative_to(program))
        inside = depth = 0
        for word, at in places(source):
            if depth == 0 and word in ("const", "static", "fn"):
                inside = word != "fn"  # const fn — тоже функция
            depth += (word in ("(", "[", "{")) - (word in (")", "]", "}"))
            if depth == 0 and word in (";", "}"):
                inside = False
            if inside and word[0].isdigit():
                other = str(int(word, 0) + 1)
                line = source.count("\n", 0, at) + 1
                spoiled = source[:at] + other + source[at + len(word) :]
                diff = "".join(difflib.unified_diff(source.splitlines(True), spoiled.splitlines(True), name, name))
                found.append({"name": f"{name}:{line}:{at - source.rfind(chr(10), 0, at)}: replace {word} with {other}", "file": name, "genre": "Number", "diff": diff})
    return found


def spoil(stand: Stand, mutant: dict) -> None:
    subprocess.run(["patch", "-s", "--no-backup-if-mismatch", mutant["file"]], cwd=stand.home, input=mutant["diff"], text=True, check=True)


def judge(stand: Stand, corpus: Corpus | None) -> dict:
    """Что стало с программой после порчи и что сказал бы каждый инструмент."""
    start = time.time()
    truth, shaky = stand.truth_twice()
    if truth is None:
        return {"built": False, "shaky": shaky, "seconds": round(time.time() - start, 2)}
    lost = sorted(set(stand.checks) - set(truth))
    if lost:
        raise SystemExit(f"пропали проверки: {lost}")
    row = {"built": True, "failed": sorted(name for name, good in truth.items() if not good), "shaky": shaky, "seconds": round(time.time() - start, 2)}
    if corpus:
        row["changed"], wavered = corpus.twice(stand.home / "target/debug/targz")
        row["shaky"] = shaky + wavered
    row["answers"] = stand.ask()
    return row


def main() -> None:
    program, items, out, part, parts = sys.argv[1:]
    stand = Stand(Path(program), Path(items), Path("/scratch"))
    spent = stand.prepare()
    print("подготовка, с:", spent, "| проверок:", len(stand.checks), flush=True)
    corpus = Corpus(Path("/scratch/corpus"), stand.home / "target/debug/targz") if "targz" in stand.pieces else None
    rows = listed(stand)
    print(f"порч всего {len(rows)}, часть {part} из {parts}", flush=True)
    with open(out, "w") as file:
        print(json.dumps({"prepare": spent, "checks": stand.seconds, "mutants": len(rows)}), file=file)
        for number, mutant in enumerate(rows):
            if number % int(parts) != int(part) - 1 and number % 100:  # каждую сотую считает каждая часть: ответы обязаны совпасть
                continue
            spoil(stand, mutant)
            row = {"number": number, "name": mutant["name"], "file": mutant["file"], "genre": mutant["genre"],
                   "function": (mutant.get("function") or {}).get("function_name"), "diff": mutant["diff"], **judge(stand, corpus)}
            print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
            stand.reset()
        # не дрожат ли проверки сами по себе: исправная программа ещё трижды
        steady = [name for _ in range(3) for name, good in stand.truth().items() if not good]
        steady += [name for _ in range(3) for name in corpus.differs(stand.home / "target/debug/targz")] if corpus else []
        print(json.dumps({"shaky": steady, "slowest": max(stand.seconds.values())}), file=file)
    print("готово, исправная программа ещё трижды:", "проходит" if not steady else steady, flush=True)


if __name__ == "__main__":
    main()
