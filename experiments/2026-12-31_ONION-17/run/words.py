"""Числа из слов отчёта, которых нет в его таблицах: каждое посчитано из итогов. words.py ПАПКА_ИТОГОВ ПОРЧИ_БЕЗ_СВИДЕТЕЛЕЙ.json ОТВЕТ.json"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from analyze import percent


def main() -> None:
    out, blind, told = map(Path, sys.argv[1:])
    result, price, edges = (json.loads((out / name).read_text()) for name in ("onion17_analyze/result.json", "onion17_analyze/price.json", "onion17_edges/edges.json"))
    seen, leak, changes = result["кто видит"], result["утечка"]["тела"], result["перемены"]["таблица"].values()
    built, nobody = sum(kind["собрались"] for kind in seen.values()), [name for kind in seen.values() for name in kind["никто"]]
    holes = {row["name"] for row in json.loads(blind.read_text()) if row["видна"]}
    inside = [name for name in seen["тела"]["никто"] if name in holes and not name.startswith("pieces/targz/")]  # на targz никто не стоит, его утечка не в счёт
    named, other = ([sum(program[key][i] for program in edges.values()) for i in (0, 1)] for key in ("папка названа как пакет", "папка названа иначе"))
    links, found = (sum(program[key] for program in edges.values()) for key in ("связей в деле", "Assay видит"))
    shook, times = (int(re.search(pattern, (out / "onion17_steady_old/old_whole.txt").read_text())[1]) for pattern in (r"same_as_the_original': (\d+)", r"повторов (\d+)"))
    size = price["опоры одного куска, в среднем"]
    told.write_text(json.dumps({
        "порч собралось": built, "не заметил никто": len(nobody), "одна из скольких": round(built / len(nobody)), "настоящих дыр": len(holes),
        "из них в телах кусков, на которых кто-то стоит": len(inside), "утечка с дырами": [leak["все свои пропустили"] + len(inside), leak["заметна"] + len(inside)],
        "утечка с дырами, %": percent(leak["все свои пропустили"] + len(inside), leak["заметна"] + len(inside)),
        "архивов в наборе": int(re.search(r"архивов (\d+)", (out / "onion17_steady/corpus.txt").read_text())[1]),
        "заметить надо было перемен": sum(row["вид"] in ("ломает", "судья") for row in changes),
        "подняло тревогу": {who: sum(row[who][0] == "заметил" for row in changes) for who in ("own", "git", "signature", "impact", "pieces")},
        "связи Assay, все программы": [links, found, percent(found, links)], "папка названа как пакет": [*named, percent(named[1], named[0])], "папка названа иначе": [*other, percent(other[1], other[0])],
        "опорных пакетов": sum(program["опорных пакетов"] for program in edges.values()), "у скольких потерян хоть один": sum(program["у скольких потерян хоть один, кого надо перепроверить"] for program in edges.values()),
        "строк переходника": sum(price["строк переходника"].values()), "опоры, КБ": {key: round(value / 1000, 1) for key, value in size.items()},
        "прежняя проверка упала": [shook, times, percent(shook, times)],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
