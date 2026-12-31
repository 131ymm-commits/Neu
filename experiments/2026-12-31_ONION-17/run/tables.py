"""Таблицы отчёта прямо из итогов: tables.py ИТОГ.json СВЯЗИ.json ЦЕНА.json"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from expect import unread

NAMES = {"own": "**правило: только свой кусок**", "near": "**правило: кусок и прямые соседи**", "rdeps": "**правило: все, кто стоит** (`rdeps`)",
         "affected": "cargo-affected с подсказками", "unhinted": "cargo-affected без подсказок", "impact": "cargo-impact", "assay": "Assay",
         "items": "hashloom «по определениям»", "pieces": "hashloom «по кускам»"}
SHORT = {"own": "свой", "near": "соседи", "rdeps": "все", "git": "Git", "signature": "public-api", "affected": "affected", "impact": "impact", "assay": "Assay", "items": "опред.", "pieces": "куски"}


def num(value) -> str:
    return "—" if value is None else f"{value:g}".replace(".", ",")


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in [head, ["---"] * len(head), *rows]) + "\n"


def choice(r: dict) -> str:
    rows = []
    for who in NAMES:
        body, number = r["выбор"]["тела"][who], r["выбор"]["числа"][who]
        rows.append([NAMES[who], *(f"{one['ложное «в порядке»']} из {one['сломано']} ({num(one['ложное, %'])} %)" for one in (body, number)),
                     "{}: {} из {}".format(*body["худший кусок"]) if body["худший кусок"] else "—",
                     *(num(body[key]) for key in ("повтор, % времени", "повтор, % проверок", "сам думает, с"))])
    return table(["кто выбирает", "ложных «в порядке», тела", "ложных «в порядке», числа", "худший кусок, тела", "повторить, % времени", "повторить, % проверок", "сам думает, с"], rows)


def price(r: dict) -> str:
    """Сколько времени просит каждый: один раз на подготовку; на вопрос «что повторить»; на перемену целиком, со сборкой и повтором."""
    ready = {"own": "правила", "near": "правила", "rdeps": "правила", "affected": "affected", "assay": "assay", "items": "hashloom items", "pieces": "hashloom pieces"}
    rows = [[NAMES.get(who, "снимок подписи, все 12 кусков"), num(r["подготовка, с"].get(ready.get(who))),
             num(r["выбор"]["тела"].get(who, {}).get("сам думает, с")), num(whole)] for who, whole in r["перемены"]["секунд на перемену, со сборкой"].items()]
    return table(["", "подготовка один раз, с", "решить, что повторить, с", "перемена целиком, с"], rows)


def leaks(r: dict) -> str:
    rows = []
    for name, one in [*r["утечка"].items(), *r["утечка по кускам"].items()]:
        rows.append([f"**{name}**" if name in r["утечка"] else f"`{name}`", one.get("заметна", 0), one.get("примеры пропустили", 0), one.get("все свои пропустили", 0),
                     num(one["утечка на одних примерах, %"]), num(one["утечка, %"]),
                     " / ".join(str(one.get(key, 0)) for key in ("прямой сосед", "дальний сосед", "только архивы"))])
    return table(["", "заметных порч", "пропустили примеры", "пропустили все свои", "утечка на примерах, %", "утечка, %", "увидел: сосед / дальний / только архивы"], rows)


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
    print(unread(r, e) or "Решённое устройством вышло всё.", "\n")
    for title, text in (("Выбор проверок", choice(r)), ("Время", price(r)), ("Утечка", leaks(r)), ("Перемены", changes(r)), ("Судья судьи", recounts(r)), ("Assay на настоящих программах", edges(e))):
        print(f"### {title}\n\n{text}")
    for kind, one in r["кто видит"].items():
        print(kind, {key: len(value) if isinstance(value, list) else value for key, value in one.items()})
    print({key: value for key, value in p.items() if key != "по кускам"})
    print(r["итог"], r["решение о выборе"], r["решение об утечке"], r["файлы обещаний для перепроверки не нужны"], f"части разошлись: {r['части разошлись']}; дрожали: {r['дрожали']}",
          {key: r["перемены"][key] for key in r["перемены"] if key != "таблица"}, sep="\n")
