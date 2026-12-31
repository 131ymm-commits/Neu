"""Судья под проверкой. Бесплатно, моделей нет.

refs.py truth  СТЕНД ИТОГ.json        — живые программы, с которых писались эталоны, против этих эталонов: обязаны пройти всё. И сколько случаев проходит программа, которая молчит.
refs.py spoils СТЕНД ПОРЧИ ИТОГ.json  — верные программы, испорченные по одному месту (spoils_box.py): замечают ли порчу закрытые случаи и открытые.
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

IMAGE = "ghcr.io/epoch-research/mirrorcode:mc_{}_rust_llm_reference-scoring_0.1.193"


def failed(rows: list[dict], got: dict[str, dict]) -> list[str]:
    return [row["id"] for row in rows if not cases.right(row, got[row["id"]])]


def truth(stand: Path) -> dict:
    plan, about, found = json.loads((HERE.parent / "plan.json").read_text()), json.loads((stand / "programs.json").read_text()), {}
    for prog in plan["проба"] + plan["проверка"]:
        opened, closed = cases.sides(cases.load(stand / "mirror", prog), prog)
        rows, image = opened + closed, IMAGE.format(prog)
        with tempfile.TemporaryDirectory() as empty:
            silent = failed(closed, cases.ask(Path(empty), ["/usr/bin/true"], closed))
            row = found[prog] = {"открытых": len(opened), "закрытых": len(closed), "молчащая проходит закрытых": len(closed) - len(silent)}
            if (pull := subprocess.run(["docker", "pull", "-q", image], capture_output=True, text=True)).returncode:
                row["образ"] = pull.stderr.strip()[-300:]
            else:
                row["образ"] = subprocess.run(["docker", "image", "inspect", "--format", "{{index .RepoDigests 0}}", image], capture_output=True, text=True).stdout.strip()
                try:
                    got = cases.ask(Path(empty), about[prog]["run"], rows, image=image, env=None)
                    row["эталон не прошёл"], row["опоздал"] = failed(rows, got), sum(one["late"] for one in got.values())
                except subprocess.SubprocessError as error:
                    row["сбой"] = str(error)[-300:]
                subprocess.run(["docker", "rmi", "-f", image], capture_output=True)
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
    found = truth(Path(stand)) if what == "truth" else spoils(Path(stand), Path(rest[0]))
    Path(rest[-1]).write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
