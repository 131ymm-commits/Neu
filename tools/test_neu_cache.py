#!/usr/bin/env python3
"""Проверка .github/workflows/neu-cache.yml на заглушке: две части одного задания подряд, а между ними чужой пуш.

Второй случай — части порознь (`# порознь`, ONION-17B): идут одновременно с одного коммита, каждая пишет свой журнал.
Повод — ERRORS № 490: вторая часть начинала с коммита запуска, не видела журнала первой и не могла записать свой.
Шаги берутся из самого workflow и выполняются в пустом репозитории на диске. Сети нет.
Запуск: python3 -B tools/test_neu_cache.py [другой файл workflow]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
STEPS = ["Вывод прошлых частей", "Прогон", "Коммит результатов"]
JOB = """#!/bin/bash
echo "работа, часть $2"; echo "$2" > "$1/part$2.txt"; rm -f "$1/lock"; [ "$2" != 1 ] || touch "$1/lock"
"""


def sh(where, line, **env):
    return subprocess.run(["bash", "-ec", line], cwd=where, env={**os.environ, **env}, capture_output=True, text=True)


def main():
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".github/workflows/neu-cache.yml"
    steps = {s.get("name"): s["run"] for s in yaml.safe_load(source.read_text(encoding="utf8"))["jobs"]["run"]["steps"] if "run" in s}
    failed = []

    def check(name, ok, more=""):
        print(("да   " if ok else "НЕТ  ") + name + ("" if ok else "\n" + more[-600:]))
        if not ok:
            failed.append(name)

    for apart in (False, True):
      with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); print("части порознь:" if apart else "части подряд:")
        start = """git init -q --bare remote.git; git init -q -b b first; cd first; git config user.name x; git config user.email x@example.com
mkdir gha_cache gha_out; cat > gha_cache/x.sh; echo 1 > other.txt; echo старое > gha_out/keep.txt
git add -A; git commit -qm start; git push -q ../remote.git b"""
        subprocess.run(["bash", "-ec", start], cwd=tmp, input=JOB, text=True, check=True)
        begin = sh(tmp / "first", "git rev-parse HEAD").stdout.strip()

        for part in (1, 2):
            place = tmp / f"part{part}"
            sh(tmp, f"git clone -q -b b remote.git part{part}; cd part{part}; git reset -q --hard {begin}")
            home, temp = tmp / f"home{part}", tmp / f"temp{part}"
            home.mkdir(), temp.mkdir()
            for name in STEPS:
                if name not in steps:
                    continue
                line = steps[name].replace("${{ matrix.job }}", "x").replace("${{ matrix.part }}", str(part)).replace("${{ matrix.apart }}", str(apart).lower())
                line = line.replace("${{ steps.run.outcome }}", "success").replace("sleep $((RANDOM % 20 + 5))", "sleep 0")
                done = sh(place, line, HOME=str(home), RUNNER_TEMP=str(temp), GITHUB_REF_NAME="b", GITHUB_ENV=str(temp / "env"), GITHUB_OUTPUT=str(temp / "output"))
                check(f"часть {part}, шаг «{name}»", done.returncode == 0, done.stdout + done.stderr)
            if part == 1 and not apart:
                sh(tmp, "git clone -q -b b remote.git other; cd other; git config user.name y; git config user.email y@example.com; echo 2 > other.txt; git commit -qam other; git push -q origin b")

        sh(tmp, "git clone -q -b b remote.git last")
        last = tmp / "last"
        if apart:
            logs = [(last / f"gha_out/x/log_{k}.txt").read_text(encoding="utf8") if (last / f"gha_out/x/log_{k}.txt").exists() else "" for k in (1, 2)]
            check("порознь: у каждой части свой журнал", [x.split("\n")[:2] for x in logs] == [[f"часть {k}", f"работа, часть {k}"] for k in (1, 2)], str(logs))
            check("порознь: вывод первой части не стёрт второй", (last / "gha_out/x/part1.txt").exists() and (last / "gha_out/x/part2.txt").exists())
            check("порознь: чужой вывод не тронут", (last / "gha_out/keep.txt").exists())
            continue
        log = (last / "gha_out/x/log.txt").read_text(encoding="utf8") if (last / "gha_out/x/log.txt").exists() else ""
        check("в журнале обе части по порядку", log.split("\n")[:4] == ["часть 1", "работа, часть 1", "часть 2", "работа, часть 2"], log)
        check("вывод обеих частей на месте", (last / "gha_out/x/part1.txt").exists() and (last / "gha_out/x/part2.txt").exists())
        check("файл, который вторая часть убрала, исчез", not (last / "gha_out/x/lock").exists())
        check("чужая правка между частями цела", (last / "other.txt").read_text() == "2\n")
        check("чужой вывод не тронут", (last / "gha_out/keep.txt").exists())

    print("проверок не прошло:", len(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
