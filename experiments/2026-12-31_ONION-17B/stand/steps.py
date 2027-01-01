"""Суд по плёнке: каждое состояние программы судится на открытых случаях, те, что лучше всех прежних, — и на закрытых. Бесплатно, моделей нет.

steps.py ПАПКА_СТЕНДА ПРОГОНЫ ИТОГ.json [--pieces ПАПКА_БАЗЫ] [--part 1/8]
Итог по каждому прогону, читает его tally.py:
- состояния: потрачено и доля открытых случаев;
- рекорды: то же и доля закрытых, только для состояний, где открытых прошло больше, чем когда-либо раньше;
- приговор — только если на плёнке нашлось состояние лучше последнего: оно собрано начисто и осуждено. Закрытые случаи в выборе не участвуют;
- расходится — только если последнее состояние прошло на плёнке не столько открытых случаев, сколько в прогоне: сколько здесь и сколько там.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402
import cases  # noqa: E402
import tally  # noqa: E402


def lay(frame: dict, files: Path, work: Path) -> None:
    """Кадр — в рабочую папку. Папка остаётся та же: она уже видна в коробке."""
    for path in work.iterdir():
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    for name, file in frame["файлы"].items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(files / file, work / name)
    for name, place in frame.get("ссылки", {}).items():
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).symlink_to(place)
    bench.vendor(work)


def judged(stand: bench.Stand, folder: Path) -> dict:
    row = json.loads((folder / "run.json").read_text())
    prog, needs = row["программа"], stand.needs(row["ветвь"])
    _, closed = stand.sides(prog)
    states, records, most = [], [], -1.0
    with tempfile.TemporaryDirectory(prefix="onion17b-") as held:
        place = Path(held)
        with tarfile.open(folder / "film.tar.xz") as saved:
            saved.extractall(place, filter="data")
        frames, files = json.loads((place / "film" / "frames.json").read_text())["кадры"], place / "film" / "files"
        work, build = place / "work", place / "build"
        work.mkdir()
        build.mkdir()
        box = stand.box.open(work, build, needs, bench.hidden(prog))
        try:
            for number, frame in enumerate(frames, 1):
                lay(frame, files, work)
                (build / "release" / prog).unlink(missing_ok=True)          # не собралось это состояние — прежней программы судить нельзя
                share, _ = bench.checks(stand, prog, box, build)
                states.append([frame["потрачено"], share])
                if share > most:
                    most, done = share, 0.0
                    if (build / "release" / prog).is_file():
                        got = bench.judge(prog, build / "release", closed)
                        done = sum(cases.right(case, got[case["id"]]) for case in closed) / len(closed)
                    records.append([frame["потрачено"], share, done])
                print(folder.name, f"кадр {number} из {len(frames)}", *(round(value, 4) for value in states[-1]), flush=True)
        finally:
            stand.box.stop(box)
        found = {"состояния": states, "рекорды": records}
        last, best = row["верно"]["открытые"] / row["случаев"]["открытые"], max(range(len(states)), key=lambda number: (states[number][1], number))
        if states[best][1] > last + 1e-9:
            lay(frames[best], files, work)
            verdict = bench.verdict(stand, prog, work, needs, place / "clean")
            verdict.pop("вышло", None)
            if verdict["верно"]["открытые"] / verdict["случаев"]["открытые"] > last:       # при чистой сборке оно могло и не подтвердиться
                found["приговор"] = verdict | {"кадр": best + 1, "потрачено": states[best][0]}
        if abs(states[-1][1] - last) > 1e-9:
            found["расходится"] = [states[-1][1], last]
    print(folder.name, "рекорды", [[round(value, 4) for value in record] for record in records], "приговор", found.get("приговор", {}).get("верно", "последнему"), found.get("расходится", ""), flush=True)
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
    folders = [path.parent for path in sorted(asked.runs.glob("*/run.json")) if json.loads(path.read_text())["конец"] not in tally.SPOILED][part - 1::parts]      # оборванные не по вине модели в счёт не идут
    with ThreadPoolExecutor(asked.threads) as pool:
        found = dict(zip([folder.name for folder in folders], pool.map(lambda folder: judged(stand, folder), folders)))
    asked.out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
