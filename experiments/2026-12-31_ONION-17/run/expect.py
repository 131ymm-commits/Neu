"""Ожидания плана, §7, и как каждое читается по данным: записано до данных.

expect.py                        — таблица для плана
expect.py ИТОГ.json СВЯЗИ.json   — исходы
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

WEAKER = ("проверка удалена", "проверка пустая", "проверка пропускается", "проверки выключены настройкой", "образец слабее", "проверка переименована")
SIGNED = ("свойство типа", "тип ответа", "тип ответа и договор")


def false(r: dict, who: str) -> list[float]:
    """Доля ложных «в порядке», % — на порчах в телах функций и на числах."""
    return [r["выбор"][kind][who]["ложное, %"] for kind in ("тела", "числа")]


def noticed(r: dict, who: str, names) -> int:
    return sum(r["перемены"]["таблица"][name][who][0] == "заметил" for name in names)


def named_alike(e: dict) -> float:
    """Доля связей, которые видит Assay, там, где папка названа как пакет; все программы вместе."""
    pairs = [one["папка названа как пакет"] for one in e.values() if "полнота, %" in one]
    return 100 * sum(found for _, found in pairs) / sum(whole for whole, _ in pairs)


EXPECT = [
    ("rdeps честен на порчах обоих видов", 0.97, lambda r, e: max(false(r, "rdeps")) == 0),
    ("cargo-affected честен на порчах в телах функций", 0.8, lambda r, e: false(r, "affected")[0] == 0),
    ("он же обманывает на числах вне функций: ложных «в порядке» больше 1 %", 0.85, lambda r, e: false(r, "affected")[1] > 1),
    ("cargo-impact обманывает на порчах в телах: ложных «в порядке» больше 10 %", 0.97, lambda r, e: false(r, "impact")[0] > 10),
    ("Assay честен на порчах обоих видов", 0.6, lambda r, e: max(false(r, "assay")) == 0),
    ("hashloom «по определениям» обманывает на порчах в телах: больше 5 %", 0.85, lambda r, e: false(r, "items")[0] > 5),
    ("hashloom «по кускам»: ложных «в порядке» не больше 1 % на порчах каждого вида", 0.75, lambda r, e: max(false(r, "pieces")) <= 1),
    ("утечка с образцом не больше 1 %", 0.3, lambda r, e: r["утечка"]["тела"]["утечка, %"] <= 1),
    ("утечка с образцом 10 % и больше", 0.1, lambda r, e: r["утечка"]["тела"]["утечка, %"] >= 10),
    ("утечка на одних примерах 10 % и больше", 0.75, lambda r, e: r["утечка"]["тела"]["утечка на одних примерах, %"] >= 10),
    ("больше половины пропущенного своими проверками видят прямые соседи", 0.65,
     lambda r, e: r["утечка"]["тела"].get("прямой сосед", 0) > r["утечка"]["тела"].get("все свои пропустили", 0) / 2),
    ("договоры окупаются для выбора проверок", 0.2, lambda r, e: bool(r["решение о выборе"]["договоры окупаются"])),
    ("порчи в телах, которые видят только архивы, есть, и их не больше 1 % собравшихся", 0.5, lambda r, e: 0 < r["кто видит"]["тела"]["только архивы, %"] <= 1),
    ("архивы не видят больше пятой части порч в телах, пойманных проверками", 0.65, lambda r, e: r["кто видит"]["тела"]["проверки поймали, архивы нет, %"] > 20),
    ("из шести перемен, где слабеют проверки, hashloom «по кускам» заметит не меньше пяти", 0.85, lambda r, e: noticed(r, "pieces", WEAKER) >= 5),
    ("из тех же шести rdeps, cargo-affected и cargo-impact не заметят ни одной", 0.75,
     lambda r, e: not any(noticed(r, who, WEAKER) for who in ("rdeps", "affected", "impact"))),
    ("cargo-public-api заметит все три смены подписи и промолчит на всех спокойных переменах", 0.75,
     lambda r, e: noticed(r, "signature", SIGNED) == 3 and not r["перемены"]["тревога на спокойной"]["signature"]),
    ("из пяти настоящих ослаблений (без переименования) пересчёт порч покажет потерю не меньше чем в трёх", 0.65,
     lambda r, e: len(set(r["судья судьи"]["видно по числу"]) - {"проверка переименована"}) >= 3),
    ("общий итог — третья строка таблицы, провал", 0.65, lambda r, e: r["итог"].startswith("для перепроверки обещания отдельными файлами не нужны")),
    ("Assay видит меньше половины связей хотя бы в двух настоящих программах из десяти", 0.85,
     lambda r, e: sum(one.get("полнота, %", 100) < 50 for one in e.values()) >= 2),
    ("там, где папка названа как пакет, Assay видит больше 90 % связей (все программы вместе)", 0.7, lambda r, e: named_alike(e) > 90),
]


def main() -> None:
    if len(sys.argv) == 1:
        print("| № | ожидание | вероятность |\n|---|---|---|")
        for number, (text, chance, _) in enumerate(EXPECT, 1):
            print(f"| {number} | {text} | {chance:g} |".replace("0.", "0,"))
        return
    result, edges = (json.loads(Path(path).read_text()) for path in sys.argv[1:])
    came = [(text, chance, bool(rule(result, edges))) for text, chance, rule in EXPECT]
    for number, (text, chance, good) in enumerate(came, 1):
        print(f"{number}. {chance:g} {'да ' if good else 'НЕТ'} {text}")
    print(f"сбылось {sum(good for *_, good in came)} из {len(came)}, Брайер {sum((chance - good) ** 2 for _, chance, good in came) / len(came):.3f}")


if __name__ == "__main__":
    main()
