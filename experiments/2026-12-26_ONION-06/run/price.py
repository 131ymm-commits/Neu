"""Цена договоров: сколько строк договоров и доказательств на строку кода. Пустые строки и пояснения не считаются.
Запуск из папки опыта: python3 -B run/price.py. Контроли (ids_broken, clones_rust) не входят: их тексты — копии."""
import json, re, sys
from pathlib import Path

PARTS = {
    "куски базы": ["base/bytes", "base/ids", "base/ids_vectorcraft", "base/ids_anicraft"],
    "библиотека": ["libraries/manifest"],
    "программы": ["programs/vector", "programs/anim", "programs/texts"],
    "настоящий текст клонов": ["clones"],
}
PROMISE = re.compile(r"^(ensures|requires)\b|^#!?\[total\]")

def lines(path, comment):
    text = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in text if line and not line.startswith(comment)]

def count(folders):
    n = {"код": 0, "договоры": 0, "доказательства": 0}
    for folder in map(Path, folders):
        for path in sorted(folder.rglob("*.rt")):
            for line in lines(path, "//"):
                n["договоры" if PROMISE.match(line) else "код"] += 1
        for path in sorted(folder.rglob("*.antt")):
            n["договоры" if "specs" in path.parts else "доказательства"] += len(lines(path, "--"))
    n["строк на строку кода"] = round((n["договоры"] + n["доказательства"]) / n["код"], 2)
    return n

price = {name: count(folders) for name, folders in PARTS.items()}
price["всего"] = count(sum(PARTS.values(), []))
json.dump(price, sys.stdout, ensure_ascii=False, indent=1); print()
