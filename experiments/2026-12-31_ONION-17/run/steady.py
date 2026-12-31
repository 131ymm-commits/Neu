"""Не дрожат ли проверки и архивы сами по себе: исправная программа много раз подряд, порч нет.

steady.py whole|disk|corpus|clock СКОЛЬКО — вся программа; только куски, которые пишут на диск; все архивы;
контроль: те же архивы, но время самой распаковки не прощается, — здесь они обязаны задрожать
"""
import sys
from collections import Counter
from pathlib import Path

import corpus
from checks import ended, report
from stand import RUN, Stand, sh

kind, count = sys.argv[1], int(sys.argv[2])
stand = Stand(Path("/w"), RUN / "contracts_items", Path("/scratch"))
program = stand.home / "target/debug/targz"
fell: Counter = Counter()
if not all(stand.truth().values()):
    fell["первый прогон"] += 1
if kind in ("corpus", "clock"):
    if kind == "clock":
        corpus.START = 0
    archives = corpus.Corpus(Path("/scratch/corpus"), program)
    again = Path("/scratch/again")
    again.mkdir()
    corpus.build(again)
    other = [name for name in archives.archives if (archives.folder / name).read_bytes() != (again / name).read_bytes()]
    print(f"архивов {len(archives.archives)}, при второй постройке другие байты: {other or 'ни у одного'}")
    for _ in range(count):
        fell.update(archives.differs(program))
else:
    only = [word for piece in ("safepath", "unpack", "targz") for word in ("-p", piece)] if kind == "disk" else []
    for _ in range(count):
        report(stand.home).unlink(missing_ok=True)
        sh("cargo", "nextest", "run", "--color", "never", *only, cwd=stand.home)
        fell.update(name for name, (good, _) in ended(stand.home).items() if not good)
print(f"{kind}: повторов {count}, ДРОЖАТ: {dict(fell) or 'никто'}")
