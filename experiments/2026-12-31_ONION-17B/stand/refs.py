"""Судья под проверкой. Бесплатно, моделей нет.

refs.py truth  СТЕНД ПРОГРАММА… ИТОГ.json — живые программы, собранные по рецептам авторов, против эталонов: обязаны пройти всё. И сколько случаев проходит программа, которая молчит.
refs.py spoils СТЕНД ПОРЧИ ИТОГ.json      — верные программы, испорченные по одному месту (spoils_box.py): замечают ли порчу закрытые случаи и открытые.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases  # noqa: E402


# Где идёт живая программа: сначала там же, где судим; не всё прошло — в образе, как у авторов
PLACES = {"в коробке судьи": "FROM work17m\n",
          "в образе как у авторов": "FROM debian:13.1\nRUN apt-get update && apt-get install -y --no-install-recommends locales-all python3 && rm -rf /var/lib/apt/lists/*\n"}
# Рецепт авторов к wren_cli стоит на Debian 11, и apt-get update там 31.12.2026 падает. Строка закрывает обе вероятные причины: просроченные списки и переезд в архив
ARCHIVED = """RUN echo 'Acquire::Check-Valid-Until "false";' > /etc/apt/apt.conf.d/99old; apt-get update || { echo 'deb [trusted=yes] http://archive.debian.org/debian bullseye main' > /etc/apt/sources.list; apt-get update; }\n"""


def failed(rows: list[dict], got: dict[str, dict]) -> list[str]:
    return [row["id"] for row in rows if not cases.right(row, got[row["id"]])]


def live(prog: str, about: dict, base: str) -> str:
    """Живая программа, собранная по рецепту авторов. Ответ — имя образа."""
    recipe = about["build"].replace("FROM debian:11 AS builder\n", "FROM debian:11 AS builder\n" + ARCHIVED)
    text = f"{recipe}\n# Final stage\n{base}COPY --from=builder /build{about['binary']} {about['binary']}\n"
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(["docker", "build", "--progress", "plain", "-t", f"live-{prog}", "-f", "-", empty], input=text, capture_output=True, text=True, timeout=3 * 3600)
    if done.returncode:
        raise RuntimeError(done.stderr[-5000:])
    return f"live-{prog}"


def truth(stand: Path, progs: list[str]) -> dict:
    every, found = json.loads((stand / "programs.json").read_text()), {}
    for prog in progs:
        about, (opened, closed) = every[prog], cases.sides(cases.load(stand / "mirror", prog), prog)
        rows, around = opened + closed, cases.ALONE | {"PATH": str(Path(about["binary"]).parent), "GOTRACEBACK": "none"}
        with tempfile.TemporaryDirectory() as empty:
            silent = failed(closed, cases.ask(Path(empty), ["/usr/bin/true"], closed))
            row = found[prog] = {"открытых": len(opened), "закрытых": len(closed), "молчащая проходит закрытых": len(closed) - len(silent)}
            for where, base in PLACES.items():
                try:
                    image = live(prog, about, base)
                    first, second = (cases.ask(Path(empty), about["run"], rows, image=image, env=around) for _ in range(2))
                except (RuntimeError, subprocess.SubprocessError) as error:
                    row[where] = {"сбой": str(error)[-5000:]}
                    continue
                bad = [set(failed(rows, got)) for got in (first, second)]
                row[where] = {"не прошла оба раза": sorted(bad[0] & bad[1]), "не прошла один раз из двух": sorted(bad[0] ^ bad[1]), "опоздала": sum(one["late"] for got in (first, second) for one in got.values())}
                if not bad[0] | bad[1]:
                    break
        print(prog, json.dumps(row, ensure_ascii=False), flush=True)
    return found


def spoils(stand: Path, folder: Path) -> dict:
    found = {}
    for home in sorted(path for path in folder.iterdir() if path.is_dir()):
        prog = home.name
        sides = dict(zip(("открытые", "закрытые"), cases.sides(cases.load(stand / "mirror", prog), prog)))
        whole = {side: failed(rows, cases.ask(home / "whole", [f"/prog/{prog}"], rows)) for side, rows in sides.items()}
        listed, rows = json.loads((home / "list.json").read_text()), []
        for number, spoil in enumerate(listed["порчи"]):
            if spoil["собралась"]:
                rows.append({"порча": spoil["порча"]} | {side: len(set(failed(part, cases.ask(home / f"{number:02}", [f"/prog/{prog}"], part, whole=60))) - set(whole[side])) for side, part in sides.items()})
        found[prog] = {"мест": listed["всего"], "порч": len(rows), "исправная не прошла": whole, "заметили закрытые": sum(row["закрытые"] > 0 for row in rows), "заметили открытые": sum(row["открытые"] > 0 for row in rows),
                       "только открытые": [row["порча"] for row in rows if row["открытые"] and not row["закрытые"]], "не заметил никто": [row["порча"] for row in rows if not row["открытые"] and not row["закрытые"]]}
        print(prog, json.dumps(found[prog], ensure_ascii=False), flush=True)
    return found


def main() -> None:
    what, stand, *rest = sys.argv[1:]
    found = truth(Path(stand), rest[:-1]) if what == "truth" else spoils(Path(stand), Path(rest[0]))
    Path(rest[-1]).write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
