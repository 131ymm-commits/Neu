"""Внутри коробки: испортить готовые утилиты uutils по одному месту и собрать каждую порчу.

spoils_box.py ИСХОДНИКИ ИТОГ СКОЛЬКО УТИЛИТА… — в итоге для каждой утилиты папка whole/ с исправной программой, папки 00, 01, … с порчами и list.json
"""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
from pathlib import Path


def build(home: Path, prog: str) -> bool:
    return subprocess.run(["cargo", "build", "--offline", "--quiet", "-p", f"uu_{prog}"], cwd=home, capture_output=True, timeout=900).returncode == 0


def patch(home: Path, spoil: dict, *back: str) -> None:
    subprocess.run(["patch", "-s", "--no-backup-if-mismatch", *back, spoil["file"]], cwd=home, input=spoil["diff"], text=True, check=True)


def main() -> None:
    home, out, count = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    for prog in sys.argv[4:]:
        listed = json.loads(subprocess.run(["cargo", "mutants", "--list", "--json", "--diff", "-p", f"uu_{prog}"], cwd=home, capture_output=True, text=True, check=True).stdout)
        listed = sorted((spoil for spoil in listed if spoil["diff"].strip()), key=lambda spoil: spoil["name"])
        random.Random(f"ONION-17B/порчи/{prog}").shuffle(listed)
        assert build(home, prog), f"{prog} не собирается"
        folder, rows = out / prog, []
        (folder / "whole").mkdir(parents=True)
        shutil.copy(home / "target/debug" / prog, folder / "whole" / prog)
        for spoil in listed:
            if sum(row["собралась"] for row in rows) == count:
                break
            patch(home, spoil)
            good, place = build(home, prog), folder / f"{len(rows):02}"
            if good:
                place.mkdir()
                shutil.copy(home / "target/debug" / prog, place / prog)
            patch(home, spoil, "-R")
            rows.append({"порча": spoil["name"], "собралась": good})
        (folder / "list.json").write_text(json.dumps({"всего": len(listed), "порчи": rows}, ensure_ascii=False))
        print(prog, "мест для порчи", len(listed), "| попробовано", len(rows), "| собралось", sum(row["собралась"] for row in rows), flush=True)


if __name__ == "__main__":
    main()
