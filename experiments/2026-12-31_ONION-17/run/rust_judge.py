"""Судья куска: сколько порч в теле куска ловят его собственные проверки. Число пишется в договор рядом с замком на проверках.

rust_judge.py ПАПКА_ПРОГРАММЫ [кусок…]
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from rust_pieces import Program, write_locks


def recount(program: Program, piece: str) -> tuple[int, int]:
    """Поймано и всего; порчи, с которыми кусок не собирается, не считаются."""
    features = program.features(piece)
    with tempfile.TemporaryDirectory() as place:
        command = ["cargo", "mutants", "--package", piece, "--test-tool", "nextest", "--output", place, *(["--features", ",".join(features)] if features else [])]
        run = subprocess.run(command, cwd=program.root, capture_output=True, text=True)
        result = Path(place, "mutants.out/outcomes.json")
        if not result.is_file():
            raise SystemExit(f"{piece}: cargo mutants не дал итога\n{run.stdout[-2000:]}\n{run.stderr[-2000:]}")
        about = json.loads(result.read_text())
    if not about["total_mutants"] and "baseline" in run.stdout + run.stderr:
        raise SystemExit(f"{piece}: исправный кусок не проходит свои проверки\n{run.stdout[-2000:]}")
    caught = about["caught"] + about["timeout"]
    return caught, caught + about["missed"]


def main() -> None:
    root, *pieces = sys.argv[1:]
    program = Program(Path(root))
    for piece in pieces or program.cargo:
        caught, every = recount(program, piece)
        path = program.root / "contracts" / f"{piece}.yaml"
        path.write_text(re.sub(r'порчи: [^"]*', f"порчи: поймано {caught} из {every}", path.read_text()))
        print(f"{piece}: поймано {caught} из {every}", flush=True)
    write_locks(program.root)


if __name__ == "__main__":
    main()
