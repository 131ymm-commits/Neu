"""Пересчёт порч (rust_judge.py) на игрушке, где ответ выведен на бумаге."""
import shutil
from pathlib import Path

from rust_judge import recount
from rust_pieces import Program
from stand import RUN

# low: double — 4 из 5 (2 + 2 тоже 4), clamp — 4 из 6 (до предела пример не доходит), count — 8 из 8
KNOWN = {"low": (16, 19), "mid": (6, 6), "top": (2, 2)}

place = Path("/scratch/judge")
shutil.copytree(RUN / "toy", place, ignore=shutil.ignore_patterns("target"))
got = {piece: recount(Program(place), piece) for piece in KNOWN}
print("поймано своими проверками, всего:", got)
print("РАСХОЖДЕНИЙ:", sum(got[piece] != KNOWN[piece] for piece in KNOWN))
