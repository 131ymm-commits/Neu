"""Мир, поручения и меры берутся из ELEPHANT-01 как есть: папка кладётся на путь, файлы сверяются с её регистрацией."""
import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OLD = REPO / "experiments" / "2026-12-25_ELEPHANT-01"
PURSE = REPO / "experiments" / "2026-12-25_ONION-01" / "bench"
NEEDED = ("elephant_world.py", "elephant_prompts.py", "elephant_analyze.py", "elephant_check.py")

sums = dict(reversed(line.split()) for line in (OLD / "registered.sha256").read_text().splitlines())
for name in NEEDED:
    assert hashlib.sha256((OLD / name).read_bytes()).hexdigest() == sums[name], f"{name} не тот, что зарегистрирован в ELEPHANT-01"
sys.path[:0] = [str(OLD), str(PURSE)]
