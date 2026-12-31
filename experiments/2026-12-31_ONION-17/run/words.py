"""Числа из слов отчёта, которых нет в его таблицах: каждое посчитано из итогов. words.py ПАПКА_ИТОГОВ ПОРЧИ_БЕЗ_СВИДЕТЕЛЕЙ.json ОТВЕТ.json"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from analyze import percent


def rows_of(out: Path, pattern: str) -> list[dict]:
    return [json.loads(line) for path in sorted(out.glob(pattern)) for line in path.read_text().splitlines()]


def only_examples(rows: list[dict]) -> dict:
    """Что ответил бы каждый, будь у кусков одни примеры: сверки убраны и из правды, и из ответов. [обманул, %]"""
    found = {}
    for kind, number in (("тела", False), ("числа", True)):
        some = [(examples(row["failed"]), {who: examples(said["checks"]) for who, said in row["answers"].items()}) for row in rows if (row["genre"] == "Number") is number]
        broken = [(failed, asked) for failed, asked in some if failed]
        missed = {who: sum(not failed & asked[who] for failed, asked in broken) for who in broken[0][1]}
        found[kind] = {"сломано": len(broken), "ложных «в порядке»": {who: [count, percent(count, len(broken))] for who, count in missed.items()},
                       "повторить примеров, в среднем": {who: round(sum(len(asked[who]) for _, asked in some) / len(some), 1) for who in broken[0][1]}}
    return found


def examples(checks: list[str]) -> set[str]:
    return {check for check in checks if "::examples " in check}


def main() -> None:
    out, blind, told = map(Path, sys.argv[1:])
    result, price, edges = (json.loads((out / name).read_text()) for name in ("onion17_analyze/result.json", "onion17_analyze/price.json", "onion17_edges/edges.json"))
    seen, leak, changes = result["кто видит"], result["утечка"]["тела"], result["перемены"]["таблица"]
    built, nobody = sum(kind["собрались"] for kind in seen.values()), [name for kind in seen.values() for name in kind["никто"]]
    holes = {row["name"]: row["как GNU tar"] == [False, True] for row in json.loads(blind.read_text()) if row["видна"]}
    inside = [name for name in seen["тела"]["никто"] if name in holes and not name.startswith("pieces/targz/")]  # на targz никто не стоит, его утечка не в счёт
    worse = [name for name in inside if not holes[name]]
    with_holes = {title: [leak["все свои пропустили"] + len(names), leak["заметна"] + len(names), percent(leak["все свои пропустили"] + len(names), leak["заметна"] + len(names))]
                  for title, names in (("одна", inside[:1]), ("все", inside), ("без тех, где как GNU tar отвечает только испорченная", worse))}
    mutants = {row["number"]: row for row in rows_of(out, "onion17_mutants_*/mutants.jsonl") if row.get("built")}
    whole = [row["says"]["own"]["seconds"] for row in rows_of(out, "onion17_changes_*/situations.jsonl") if changes[row["name"]]["own"][1] == 52]
    same, other = "папка названа как пакет", "папка названа иначе"
    links = {title: [sum(edges[name][key][i] for name in names) for i in (0, 1)]
             for title, key, names in ((same, same, edges), (other, other, edges), (f"{same}, без uv", same, edges.keys() - {"uv"}), (f"{same}, deno и wasmtime", same, ("deno", "wasmtime")))}
    links["все программы"] = [sum(program[key] for program in edges.values()) for key in ("связей в деле", "Assay видит")]
    shook, times = (int(re.search(pattern, (out / "onion17_steady_old/old_whole.txt").read_text())[1]) for pattern in (r"same_as_the_original': (\d+)", r"повторов (\d+)"))
    told.write_text(json.dumps({
        "порч": result["порч"], "не собралось": result["порч"] - built, "собралось": built, "не заметил никто": len(nobody), "одна из скольких": round(built / len(nobody)),
        "видны на своём входе": len(holes), "из них как GNU tar отвечает только испорченная": Counter(name.split("/")[1] for name, gnu in holes.items() if gnu),
        "остальных": sum(not gnu for gnu in holes.values()), "в телах кусков, на которых кто-то стоит": len(inside), "утечка с дырами": with_holes,
        "одни примеры": only_examples(list(mutants.values())),
        "архивов в наборе": int(re.search(r"архивов (\d+)", (out / "onion17_steady/corpus.txt").read_text())[1]),
        "заметить надо было перемен": sum(row["вид"] in ("ломает", "судья") for row in changes.values()),
        "подняло тревогу": {who: sum(row[who][0] == "заметил" for row in changes.values()) for who in ("own", "git", "signature", "impact", "pieces")},
        "проверок на всех переменах": {who: sum(row[who][1] for row in changes.values()) for who in ("own", "near", "rdeps", "affected", "pieces")},
        "ломает, а свой кусок велит прогнать всё": [name for name, row in changes.items() if row["вид"] == "ломает" and row["own"][1] == 52], "прогнать всё, с по часам": [min(whole), max(whole)],
        "связи Assay": {title: [*pair, percent(pair[1], pair[0])] for title, pair in links.items()},
        "опорных пакетов": sum(program["опорных пакетов"] for program in edges.values()), "у скольких потерян хоть один": sum(program["у скольких потерян хоть один, кого надо перепроверить"] for program in edges.values()),
        "строк переходника": sum(price["строк переходника"].values()), "опоры, КБ": {key: round(value / 1000, 1) for key, value in price["опоры одного куска, в среднем"].items()},
        "прежняя проверка упала": [shook, times, percent(shook, times)],
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
