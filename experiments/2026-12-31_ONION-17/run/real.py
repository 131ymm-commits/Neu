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

from corpus import NOW, Corpus, clean, compare, tool, tree
from mutants import spoil
from stand import must, sh


class Real(Corpus):
    """Тот же набор ответов исправной программы, но архивы не построены, а скачаны."""

    def __init__(self, folder: Path, program: Path):
        self.folder, self.archives = folder, sorted(path.name for path in folder.glob("*.arc"))
        with ThreadPoolExecutor(4) as pool:
            self.want = dict(zip(self.archives, pool.map(lambda name: self.answer(program, name), self.archives)))


def dates(real: Real, program: Path, name: str) -> dict:
    """У скольких записей дата не та, что после GNU tar, и у скольких вместо неё 1970 год."""
    out = real.folder / "both"
    (out / "gnu").mkdir(parents=True)
    tool(program, "x", real.folder / name, out / "ours"), tool("tar", "-xpf", real.folder / name, "-C", out / "gnu")
    ours, theirs = tree(out / "ours"), tree(out / "gnu")
    clean(out)
    pairs = [[NOW if side[path][2] == NOW else max(side[path][2] // 10**9, 1) for side in (ours, theirs)] for path in ours.keys() & theirs.keys()]
    return {"записей": len(pairs), "дата другая": sum(a != b for a, b in pairs), "1970 год вместо даты": sum(a == 1 != b for a, b in pairs)}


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
    odd = {name: {"чем": what, **dates(real, healthy, name)} for name, what in odd.items()}
    real.archives = [name for name in real.archives if name not in late]
    found = {"архивов": by_source(real.want), "не закончила за 5 с": late, "отказов": refused, "не так, как GNU tar": odd,
             "архивов с другим временем": sum(what["чем"] == ["время"] for what in odd.values()),
             "архивов, где вместо даты 1970 год": by_source(name for name, what in odd.items() if what["1970 год вместо даты"]), "порчи": []}
    print("архивов", found["архивов"], "| не закончила", late, "| отказов", refused, "| не так, как GNU tar", len(odd), "| вместо даты 1970 год", found["архивов, где вместо даты 1970 год"], flush=True)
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
