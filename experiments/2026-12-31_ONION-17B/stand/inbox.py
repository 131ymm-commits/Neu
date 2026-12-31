"""Внутри коробки судьи: ответы программы на случаи. inbox.py ЗАДАНИЕ.json ИТОГ.json

Порядок тот же, что у исполнителя MirrorCode (mc/_data/batch_score_test_cases.py): своя пустая папка run, файлы случая, вход через трубу, две секунды.
Отличий два: случаи идут в четыре потока, а ответ пишется в файл с пределом размера, чтобы программа, которая печатает без конца, не уронила стенд.
"""
from __future__ import annotations

import base64
import json
import os
import resource
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SECONDS, THREADS = 2, 4
MOST = 16 << 20                          # байт на ответ: самый длинный эталон — 11 МБ
KEPT = 100 << 20                         # байт на все ответы вместе: у самой многословной программы эталонов на 37 МБ
kept = {"байт": 0}
LATE = {"code": None, "late": True, "broken": False, "out": "", "err": ""}


def answer(command: list[str], env: dict, case: dict, place: Path) -> dict:
    run = place / "run"
    shutil.rmtree(run, ignore_errors=True)
    run.mkdir(parents=True, exist_ok=True)       # осталась, если программа закрыла в ней папку от всех: стереть такую нельзя
    for name, file in case["files"].items():
        path = run / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(file["content"]) if file["format"] == "bytes_base64" else file["content"].encode())
    with open(place / "out", "w+b") as out, open(place / "err", "w+b") as err:
        try:
            code = subprocess.run([*command, *case["args"]], input=case["stdin"].encode(), stdout=out, stderr=err, env=env | case["env"], cwd=run, timeout=SECONDS).returncode
        except subprocess.TimeoutExpired:
            return LATE
        except (OSError, ValueError) as error:
            return {"code": None, "late": False, "broken": False, "out": "", "err": str(error)}
    found, broken = {}, False
    for name in ("out", "err"):
        size = (place / name).stat().st_size
        flood = size >= MOST or kept["байт"] + size > KEPT       # от потока храним начало и считаем ответ неверным: целиком он не влез бы в память коробки
        kept["байт"] += 0 if flood else size
        with open(place / name, "rb") as said:
            data = said.read(2000 if flood else -1)
        try:
            found[name] = data.decode()
        except UnicodeDecodeError:
            found[name], broken = data.decode(errors="replace"), True
        broken |= flood
    return {"code": code, "late": False, "broken": broken, **found}


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text())
    around = dict(os.environ) if job["env"] is None else job["env"]
    end, found = time.monotonic() + job["whole"], {}
    resource.setrlimit(resource.RLIMIT_FSIZE, (MOST, resource.RLIM_INFINITY))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def part(number: int) -> None:
        for case in job["cases"][number::THREADS]:
            found[case["id"]] = LATE if time.monotonic() > end else answer(job["command"], around, case, Path("/tmp", str(number)))

    with ThreadPoolExecutor(THREADS) as pool:
        list(pool.map(part, range(THREADS)))
    resource.setrlimit(resource.RLIMIT_FSIZE, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
    Path(sys.argv[2]).write_text(json.dumps(found))


if __name__ == "__main__":
    main()
