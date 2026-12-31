"""Таблицы отчёта прямо из итогов: tables.py ИТОГ.json СВЯЗИ.json ЦЕНА.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

NAMES = {"own": "**правило: только свой кусок**", "near": "**правило: кусок и прямые соседи**", "rdeps": "**правило: все, кто стоит** (`rdeps`)", "affected": "cargo-affected", "impact": "cargo-impact", "assay": "Assay", "items": "hashloom «по определениям»",
         "pieces": "hashloom «по кускам»", "signature": "cargo-public-api", "git": "Git и одна строка"}
SHORT = {"rdeps": "rdeps", "affected": "affected", "impact": "impact", "assay": "Assay", "signature": "public-api", "git": "Git", "items": "опред.", "pieces": "куски"}


def num(value) -> str:
    return "—" if value is None else f"{value:g}".replace(".", ",")


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in [head, ["---"] * len(head), *rows]) + "\n"


def choice(r: dict) -> str:
    rows = []
    for who in ("own", "near", "rdeps", "affected", "impact", "assay", "items", "pieces"):
        body, number = r["выбор"]["тела"][who], r["выбор"]["числа"][who]
        rows.append([NAMES[who], *(f"{one['ложное «в порядке»']} из {one['сломано']} ({num(one['ложное, %'])} %)" for one in (body, number)),
                     *(num(body[key]) for key in ("повтор, % времени", "повтор, % проверок", "сам думает, с"))])
    return table(["инструмент", "ложных «в порядке», тела", "ложных «в порядке», числа", "повторить, % времени", "повторить, % проверок", "сам думает, с"], rows)


def leaks(r: dict) -> str:
    rows = []
    for name, one in [*r["утечка"].items(), *r["утечка по кускам"].items()]:
        rows.append([f"**{name}**" if name in r["утечка"] else f"`{name}`", one.get("заметна", 0), one.get("примеры пропустили", 0), one.get("все свои пропустили", 0),
                     num(one["утечка на одних примерах, %"]), num(one["утечка, %"]),
                     " / ".join(str(one.get(key, 0)) for key in ("прямой сосед", "дальний сосед", "только архивы"))])
    return table(["", "заметных порч", "пропустили примеры", "пропустили все свои", "утечка на примерах, %", "утечка с образцом, %", "увидел: сосед / дальний / только архивы"], rows)


def changes(r: dict) -> str:
    rows = [[name, one["вид"], one["упало"], *("**да**" if one[who][0] == "заметил" else "" for who in SHORT)] for name, one in r["перемены"]["таблица"].items()]
    return table(["перемена", "вид", "упало", *SHORT.values()], sorted(rows, key=lambda row: ["спокойная", "ломает", "судья", "договор"].index(row[1])))


def recounts(r: dict) -> str:
    said = r["судья судьи"]
    whole = table(["кусок", "поймано своими", "всего", "доля, %"], [[f"`{p}`", c, n, num(round(100 * c / n, 1))] for p, (c, n) in said["поймано своими, всего"].items()])
    weak = table(["ослабление", "кусок", "было", "стало", "всего"], [[name, f"`{p}`", one["было"][0], one["стало"][0], one["стало"][1]] for name, ps in said["ослабленные"].items() for p, one in ps.items()])
    return whole + "\n" + weak + f"\nУ меня иначе: {said['у меня иначе'] or 'нигде'}\n"


def edges(e: dict) -> str:
    keys = ("пакетов", "связей в деле", "Assay видит", "полнота, %", "лишние связи", "опорных пакетов", "у скольких потерян хоть один, кого надо перепроверить")
    return table(["программа", *keys], [[name, *(num(one[key]) for key in keys)] if "полнота, %" in one else [name, one["не вышло"], *[""] * (len(keys) - 1)] for name, one in e.items()])


if __name__ == "__main__":
    r, e, p = (json.loads(Path(path).read_text()) for path in sys.argv[1:])
    for title, text in (("Выбор проверок", choice(r)), ("Утечка", leaks(r)), ("Перемены", changes(r)), ("Судья судьи", recounts(r)), ("Assay на настоящих программах", edges(e))):
        print(f"### {title}\n\n{text}")
    for kind, one in r["кто видит"].items():
        print(kind, {key: len(value) if isinstance(value, list) else value for key, value in one.items()})
    print({key: value for key, value in p.items() if key != "по кускам"})
    print(r["решение о выборе"], r["решение об утечке"], r["итог"], r["файлы обещаний для перепроверки не нужны"], {key: r["перемены"][key] for key in r["перемены"] if key != "таблица"}, sep="\n")
