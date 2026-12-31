"""Что давала каждая часть денег: состояния, на которых счёт программы становился лучше, судятся на закрытых случаях. Бесплатно, моделей нет.

steps.py ПАПКА_СТЕНДА ПРОГОНЫ ИТОГ.json [--pieces ПАПКА_БАЗЫ] [--part 1/4]
Итог: прогон -> [потрачено, доля открытых по записи прогона, доля закрытых по судье] на каждое состояние. Читает его tally.py.
"""
from __future__ import annotations

import argparse
import json
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402


def judged(stand: bench.Stand, folder: Path) -> list[list[float]]:
    row, found = json.loads((folder / "run.json").read_text()), []
    with tempfile.TemporaryDirectory() as place:
        with tarfile.open(folder / "steps.tar.xz") as saved:
            saved.extractall(place, filter="data")
        for number, (spent, opened) in enumerate(row["шаги"], 1):
            work = Path(place, "steps", str(number))
            work.mkdir(exist_ok=True)               # модель удалила всё: папки в записи нет, а промахи есть
            bench.vendor(work)
            seen = bench.verdict(stand, row["программа"], work, stand.needs(row["ветвь"]), Path(place, f"build-{number}"))
            found.append([spent, opened, seen["верно"]["закрытые"] / seen["случаев"]["закрытые"]])
            print(folder.name, number, *(round(value, 4) for value in found[-1]), flush=True)
    return found


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("kit", type=Path)
    ask.add_argument("runs", type=Path)
    ask.add_argument("out", type=Path)
    ask.add_argument("--pieces", type=Path)
    ask.add_argument("--part", default="1/1")
    ask.add_argument("--threads", type=int, default=2)
    asked = ask.parse_args()
    part, parts = map(int, asked.part.split("/"))
    stand = bench.Stand(kit=asked.kit, out=asked.out.parent, client=None, purse=None, pieces=asked.pieces)
    folders = sorted(path.parent for path in asked.runs.glob("*/run.json"))[part - 1::parts]
    with ThreadPoolExecutor(asked.threads) as pool:
        found = dict(zip([folder.name for folder in folders], pool.map(lambda folder: judged(stand, folder), folders)))
    asked.out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
