"""Архивы, которые люди раздают: согласна ли на них программа с GNU tar и видны ли порчи, которых проверки не заметили. Задним числом, на правила чтения не влияет.

real.py ПРОГРАММА АРХИВЫ ИТОГ.json ОТВЕТ.json ПОРЧИ.jsonl…
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from corpus import Corpus, compare
from mutants import spoil
from stand import must, sh


class Real(Corpus):
    """Тот же набор ответов исправной программы, но архивы не построены, а скачаны."""

    def __init__(self, folder: Path, program: Path):
        self.folder, self.archives = folder, sorted(path.name for path in folder.glob("*.arc"))
        with ThreadPoolExecutor(4) as pool:
            self.want = dict(zip(self.archives, pool.map(lambda name: self.answer(program, name), self.archives)))


def by_source(names) -> dict[str, int]:
    return dict(Counter(name.split("-")[0] for name in names))


def main() -> None:
    program, archives, result, told, *parts = map(Path, sys.argv[1:])
    rows = {row["name"]: row for part in parts for row in map(json.loads, part.read_text().splitlines()) if "number" in row}
    seen = json.loads(result.read_text())["кто видит"].values()
    place = Path(tempfile.mkdtemp())
    home, healthy = place / "program", place / "targz"
    shutil.copytree(program, home, ignore=shutil.ignore_patterns("target"))
    must(sh("cargo", "build", "-q", cwd=home))
    shutil.copy(home / "target/debug/targz", healthy)
    real = Real(archives, healthy)
    late = [name for name, answer in real.want.items() if ("не закончила",) in answer]
    refused = [name for name, answer in real.want.items() if name not in late and answer[1][0]]
    odd = {name: what for name in real.archives if name not in late and (what := compare(real, healthy, name))}
    real.archives = [name for name in real.archives if name not in late]
    found = {"архивов": by_source(real.want), "не закончила за 5 с": late, "отказов": refused, "не так, как GNU tar": odd, "порчи": []}
    print("архивов", found["архивов"], "| не закончила", late, "| отказов", refused, "| не так, как GNU tar", len(odd), flush=True)
    for name, what in odd.items():
        print("  ", name, str(what)[:300], flush=True)
    for kind in ("никто", "только архивы"):
        for name in (one for table in seen for one in table[kind]):
            source = home / rows[name]["file"]
            saved = source.read_text()
            spoil(type("", (), {"home": home}), rows[name])
            must(sh("cargo", "build", "-q", cwd=home))
            on = real.differs(home / "target/debug/targz", enough=len(real.archives) + 1)
            source.write_text(saved)
            found["порчи"].append({"name": name, "видели прежде": kind, "видна на": by_source(on)})
            print("видна на", len(on), by_source(on), "|", kind, "|", name, flush=True)
    told.write_text(json.dumps(found, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
