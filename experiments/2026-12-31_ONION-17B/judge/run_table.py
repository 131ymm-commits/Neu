"""Внутри коробки: прогнать случаи на одной программе и записать, что вышло. Ожидаемых ответов здесь нет.

run_table.py ДЕЛО.json ИТОГ.json — в деле путь к программе и случаи: команда, входные файлы, окружение, подстановки.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

SECONDS = 10
WHOLE = 240      # на всё дело: программа, которая виснет на каждом случае, не держит стенд час
MOST = 1 << 20  # больше мегабайта вывода ни в одной таблице не ждут
# как в движке GNU: подстановка применяется к каждой строке
CHANGE = 'my $how = shift; while (defined(my $line = <STDIN>)) { eval "\\$_ = \\$line; $how; \\$line = \\$_"; print $line }'


def one(case: dict, bin: str, end: float) -> dict:
    if time.monotonic() > end:
        return {"key": case["key"], "code": None, "late": True, "out": "", "err": ""}
    place = tempfile.mkdtemp()
    try:
        for name, inside in case["files"].items():
            with open(os.path.join(place, name), "wb") as file:
                file.write(base64.b64decode(inside))
        env = {"PATH": f"{bin}:/usr/bin:/bin", "HOME": "/tmp", "SHELL": "/bin/sh"} | case["env"]
        env = {name: value for name, value in env.items() if name not in case["gone"] or name in ("PATH", "HOME", "SHELL")}
        name = case["id"]
        line = b"ulimit -f 65536; " + base64.b64decode(case["before"]) + case["prog"].encode() + b" " + base64.b64decode(case["args"])
        line += f" > {name}.O 2> {name}.E".encode()
        late = False
        with subprocess.Popen([b"/bin/sh", b"-c", line], cwd=place, env=env, stdin=subprocess.DEVNULL, start_new_session=True) as child:
            try:
                code = child.wait(SECONDS)
            except subprocess.TimeoutExpired:
                code, late = None, True
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        said = {}
        for kind, end in (("out", "O"), ("err", "E")):
            with open(os.path.join(place, f"{name}.{end}"), "rb") as file:
                said[kind] = file.read(MOST)
            if how := case["subst"].get(kind.upper()):
                said[kind] = subprocess.run(["perl", "-e", CHANGE, how], input=said[kind], stdout=subprocess.PIPE, check=True).stdout
        return {"key": case["key"], "code": code, "late": late} | {kind: base64.b64encode(text).decode() for kind, text in said.items()}
    finally:
        shutil.rmtree(place, ignore_errors=True)


def main() -> None:
    with open(sys.argv[1]) as file:
        job = json.load(file)
    bin = tempfile.mkdtemp()
    for prog in {case["prog"] for case in job["cases"]}:
        os.symlink(job["program"].replace("{}", prog), os.path.join(bin, prog))
    end = time.monotonic() + WHOLE
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda case: one(case, bin, end), job["cases"]))
    with open(sys.argv[2], "w") as file:
        json.dump(rows, file)


if __name__ == "__main__":
    main()
