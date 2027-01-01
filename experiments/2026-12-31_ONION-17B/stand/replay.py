"""Проиграть заново уже оплаченный прогон: те же команды модели в такой же коробке. Моделей нет, бесплатно. Нужен прогонам, сделанным до плёнки: она выходит у них такой, какой вышла бы тогда.

replay.py ПАПКА_СТЕНДА ПАПКА_ПРОГОНА… ИТОГ — в итоге по каждому прогону film.tar.xz и run.json, дальше их судит steps.py.
Сошлось ли проигранное с настоящим, видно там же: открытых случаев в конце должно пройти столько же.
"""
from __future__ import annotations

import json
import lzma
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench  # noqa: E402

SKIPPED = ("This call was cut off at the output limit", "The limit of tool calls is reached", "This call was not run")      # эти вызовы и тогда не исполнялись


def calls(talk: dict) -> list[tuple[float, str, dict]]:
    """Вызовы модели по порядку: сколько к каждому было потрачено, какой инструмент и с чем."""
    prices, found, spent, unrun = iter(talk["вызовы"]), [], 0.0, set()
    for message in talk["переписка"]:
        for part in message["content"] if isinstance(message["content"], list) else []:
            if part.get("type") == "tool_result" and str(part["content"]).startswith(SKIPPED):
                unrun.add(part["tool_use_id"])
    for message in talk["переписка"]:
        if message["role"] != "assistant":
            continue
        spent += next(prices)["цена"]
        found += [(spent, part["name"], part["input"]) for part in message["content"] if part.get("type") == "tool_use" and part["id"] not in unrun]
    return found


def played(stand: bench.Stand, folder: Path, out: Path) -> None:
    row, talk = json.loads((folder / "run.json").read_text()), json.loads(lzma.decompress((folder / "talk.json.xz").read_bytes()))
    prog, arm, place = row["программа"], row["ветвь"], Path(tempfile.mkdtemp(prefix="onion17b-"))
    try:
        work, build = place / "work", place / "build"
        build.mkdir()
        _, sees = bench.prepare(stand, prog, arm, place)
        film, box = bench.Film(work, place / "film"), stand.box.open(work, build, sees, bench.hidden(prog))
        try:
            tools = bench.hands(stand, box, lambda: bench.checks(stand, prog, box, build)[1])
            for spent, name, asked in calls(talk):
                tools[name](asked)
                if name == "run_checks" and row.get("сводок") is None:      # до четвёртого чтения стенда проверка уводила оболочку модели в /work, и дальше модель работала оттуда
                    tools["bash"]({"command": "cd /work"})
                film.shoot(spent)
        finally:
            stand.box.stop(box)
        (out / folder.name).mkdir(parents=True)
        film.save(out / folder.name / "film.tar.xz")
        (out / folder.name / "run.json").write_text(json.dumps(row | {"кадров": len(film.frames), "проиграно заново": str(folder)}, ensure_ascii=False, indent=1) + "\n")
        print(folder.name, "вызовов", len(calls(talk)), "кадров", len(film.frames), flush=True)
    finally:
        shutil.rmtree(place, ignore_errors=True)


def main() -> None:
    kit, *folders, out = map(Path, sys.argv[1:])
    stand = bench.Stand(kit=kit, out=out, client=None, purse=None)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda folder: played(stand, folder, out), folders))


if __name__ == "__main__":
    main()
