"""Не дрожат ли проверки и архивы сами по себе: исправная программа много раз подряд, порч нет.

steady.py whole|disk|corpus СКОЛЬКО — вся программа; только куски, которые пишут на диск; все архивы
"""
import sys
from collections import Counter
from pathlib import Path

from checks import ended, report
from corpus import Corpus
from stand import RUN, Stand, sh

kind, count = sys.argv[1], int(sys.argv[2])
stand = Stand(Path("/w"), RUN / "contracts_items", Path("/scratch"))
fell: Counter = Counter()
if not all(stand.truth().values()):
    fell["первый прогон"] += 1
if kind == "corpus":
    corpus = Corpus(Path("/scratch/corpus"), stand.home / "target/debug/targz")
    for _ in range(count):
        fell.update(corpus.differs(stand.home / "target/debug/targz"))
else:
    only = [word for piece in ("safepath", "unpack", "targz") for word in ("-p", piece)] if kind == "disk" else []
    for _ in range(count):
        report(stand.home).unlink(missing_ok=True)
        sh("cargo", "nextest", "run", "--color", "never", *only, cwd=stand.home)
        fell.update(name for name, (good, _) in ended(stand.home).items() if not good)
print(f"{kind}: повторов {count}, ДРОЖАТ: {dict(fell) or 'никто'}")
