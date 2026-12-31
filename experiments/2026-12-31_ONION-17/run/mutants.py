"""Порчи: каждую правку cargo-mutants внести, прогнать все проверки и спросить каждый инструмент, что он повторил бы.

mutants.py ПРОГРАММА ДОГОВОРЫ-ПО-ОПРЕДЕЛЕНИЯМ ИТОГ.jsonl ЧАСТЬ ВСЕГО
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from corpus import Corpus
from stand import Stand, must, sh


def listed(stand: Stand) -> list[dict]:
    """Все порчи программы по порядку; имя порчи — «файл:строка:столбец: что сделано»."""
    return json.loads(must(sh("cargo", "mutants", "--list", "--json", "--diff", cwd=stand.home)))


def spoil(stand: Stand, mutant: dict) -> None:
    subprocess.run(["patch", "-s", "--no-backup-if-mismatch", mutant["file"]], cwd=stand.home, input=mutant["diff"], text=True, check=True)


def judge(stand: Stand, corpus: Corpus | None) -> dict:
    """Что стало с программой после порчи и что сказал бы каждый инструмент."""
    start = time.time()
    truth = stand.truth()
    if truth is None:
        return {"built": False, "seconds": round(time.time() - start, 2)}
    lost = sorted(set(stand.checks) - set(truth))
    if lost:
        raise SystemExit(f"пропали проверки: {lost}")
    row = {"built": True, "failed": sorted(name for name, good in truth.items() if not good), "seconds": round(time.time() - start, 2)}
    if corpus:
        row["changed"] = corpus.differs(stand.home / "target/debug/targz")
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
        print(json.dumps({"prepare": spent, "checks": stand.seconds, "rdeps": {p: sorted(c) for p, c in stand.rdeps.items()}, "mutants": len(rows)}), file=file)
        for number, mutant in enumerate(rows):
            if number % int(parts) != int(part) - 1:
                continue
            spoil(stand, mutant)
            row = {"number": number, "name": mutant["name"], "file": mutant["file"], "genre": mutant["genre"],
                   "function": (mutant.get("function") or {}).get("function_name"), "diff": mutant["diff"], **judge(stand, corpus)}
            print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
            stand.reset()
    print("готово", flush=True)


if __name__ == "__main__":
    main()
