"""Те же порчи после того, как слабые места закрыты: заметили ли каждую сами проверки. Если нет — отвечает ли испорченная программа
иначе, чем исправная, хоть на одном архиве: на 400 построенных и 1500 спорных.

again.py ПРОГРАММА ИТОГ.jsonl ЧАСТЬ ВСЕГО [ФАЙЛ…] — порчи всей программы или только названных файлов
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import odd
from corpus import Corpus
from mutants import listed, spoil
from stand import RUN, Stand


def main() -> None:
    program, out, part, parts, *only = sys.argv[1:]
    place = Path(tempfile.mkdtemp())
    stand = Stand(Path(program), RUN / "contracts_items", place)
    healthy = stand.truth()
    if not healthy or not all(healthy.values()):
        raise SystemExit("исправная программа не проходит проверки:\n" + stand.said.stderr[-6000:])
    targz = stand.home / "target/debug/targz"
    corpus = Corpus(place / "corpus", targz)
    strange = Corpus(place / "strange", targz, odd.build)
    rows = [mutant for mutant in listed(stand) if not only or mutant["file"] in only]
    print(f"проверок {len(healthy)}, порч {len(rows)}, часть {part} из {parts}", flush=True)
    with open(out, "w") as file:
        for number, mutant in enumerate(rows):
            if number % int(parts) != int(part) - 1:
                continue
            spoil(stand, mutant)
            truth = stand.truth()
            row = {"number": number, "name": mutant["name"], "file": mutant["file"], "built": truth is not None,
                   "failed": sorted(name for name, good in (truth or {}).items() if not good)}
            if row["built"] and not row["failed"]:
                row["diff"] = mutant["diff"]
                row["corpus"], row["odd"] = corpus.differs(targz), strange.differs(targz)
                print("не заметил никто:", row["name"], "| построенные архивы", row["corpus"], "| спорные", row["odd"], flush=True)
            print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
            stand.reset()
    print("готово", flush=True)


if __name__ == "__main__":
    main()
