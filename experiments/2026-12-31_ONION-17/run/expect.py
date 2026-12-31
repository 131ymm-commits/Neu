"""Ожидания плана, §7, и как каждое читается по данным: записано до данных.

expect.py                        — таблицы для плана
expect.py ИТОГ.json СВЯЗИ.json   — исходы
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

WEAKER = ("проверка удалена", "проверка пустая", "проверка пропускается", "проверки выключены настройкой", "образец слабее")
SIGNED = ("свойство типа", "тип ответа", "тип ответа и договор")


def false(r: dict, who: str) -> list[float]:
    """Доля ложных «в порядке», % — на порчах в телах функций и на числах."""
    return [r["выбор"][kind][who]["ложное, %"] for kind in ("тела", "числа")]


def noticed(r: dict, who: str, names) -> int:
    return sum(r["перемены"]["таблица"][name][who][0] == "заметил" for name in names)


def neighbours(r: dict) -> bool | None:
    """Больше ли половины пропущенного видят прямые соседи; None — пропущено меньше трёх, судить не о чем."""
    missed = r["утечка"]["тела"].get("все свои пропустили", 0)
    return None if missed < 3 else r["утечка"]["тела"].get("прямой сосед", 0) > missed / 2


def blind_twice(e: dict) -> bool | None:
    """Меньше половины связей хотя бы в двух программах; None — измерено меньше восьми и двух таких не нашлось."""
    measured = [one["полнота, %"] for one in e.values() if "полнота, %" in one]
    return sum(share < 50 for share in measured) >= 2 or (None if len(measured) < 8 else False)


def named_alike(e: dict) -> bool | None:
    """Больше ли 90 % связей видит Assay там, где папка названа как пакет; все программы вместе."""
    pairs = [one["папка названа как пакет"] for one in e.values() if "полнота, %" in one]
    whole = sum(whole for whole, _ in pairs)
    return sum(found for _, found in pairs) / whole > 0.9 if whole else None


# Решено устройством: это не предсказания. Не выйдет хоть одно — неверен стенд или я неверно прочёл инструмент, и итог не читается, пока причина не найдена.
KNOWN = [
    ("правило «все, кто стоит» честно на порчах обоих видов", lambda r, e: max(false(r, "rdeps")) == 0),
    ("Assay на порчах честен: на этой программе он видит все 13 связей", lambda r, e: max(false(r, "assay")) == 0),
    ("cargo-affected без подсказок на числах обманывает больше чем в половине случаев", lambda r, e: false(r, "unhinted")[1] > 50),
    ("он же без подсказок обманывает и на порчах в телах, больше 1 %: программу, запущенную из проверки, он не видит", lambda r, e: false(r, "unhinted")[0] > 1),
    ("hashloom «по определениям» на порчах в телах обманывает больше чем в 5 % случаев: закрытых функций нет ни в одном договоре", lambda r, e: false(r, "items")[0] > 5),
    ("cargo-impact на порчах в телах обманывает больше чем в 10 % случаев", lambda r, e: false(r, "impact")[0] > 10),
    ("пять перемен, где слабеют проверки, hashloom «по кускам» замечает все", lambda r, e: noticed(r, "pieces", WEAKER) == 5),
    ("из них же три правила, cargo-affected и cargo-impact не замечают ни одной",
     lambda r, e: not any(noticed(r, who, WEAKER) for who in ("own", "near", "rdeps", "affected", "impact"))),
    ("дрожь ничего не решает: засчитать всё сомнительное прошедшим или упавшим — вывод один", lambda r, e: not r["решила бы дрожь"]),
]
# Тоже не предсказание, но и не проверка стенда: провал рассуждения — находка, она пойдёт в отчёт первой.
REASON = "рассуждение §6: файлы обещаний для перепроверки не нужны"

EXPECT = [
    ("cargo-affected с подсказками честен на порчах в телах функций", 0.9, lambda r, e: false(r, "affected")[0] == 0),
    ("правилу «только свой кусок» можно верить", 0.35, lambda r, e: "own" in r["решение о выборе"]["можно верить"]),
    ("правилу «кусок и прямые соседи» можно верить", 0.85, lambda r, e: "near" in r["решение о выборе"]["можно верить"]),
    ("найдётся инструмент, которому можно верить и который дешевле выбранного правила на треть", 0.1, lambda r, e: bool(r["решение о выборе"]["вместо правила"])),
    ("утечка не больше 1 %", 0.25, lambda r, e: r["утечка"]["тела"]["утечка, %"] <= 1),
    ("утечка 10 % и больше", 0.1, lambda r, e: r["утечка"]["тела"]["утечка, %"] >= 10),
    ("утечка на одних примерах 10 % и больше", 0.75, lambda r, e: r["утечка"]["тела"]["утечка на одних примерах, %"] >= 10),
    ("больше половины пропущенного своими проверками видят прямые соседи", 0.6, lambda r, e: neighbours(r)),
    ("есть порчи в телах, которые видят только архивы", 0.65, lambda r, e: bool(r["кто видит"]["тела"]["только архивы"])),
    ("архивы не видят больше пятой части порч в телах, пойманных проверками", 0.65, lambda r, e: r["кто видит"]["тела"]["проверки поймали, архивы нет, %"] > 20),
    ("cargo-public-api заметит все три смены подписи и промолчит на всех спокойных переменах", 0.8,
     lambda r, e: noticed(r, "signature", SIGNED) == 3 and not r["перемены"]["лишняя тревога"]["signature"]),
    ("из пяти ослаблений пересчёт порч покажет потерю не меньше чем в трёх", 0.65, lambda r, e: len(r["судья судьи"]["видно по числу"]) >= 3),
    ("Assay видит меньше половины связей хотя бы в двух настоящих программах", 0.85, lambda r, e: blind_twice(e)),
    ("там, где папка названа как пакет, Assay видит больше 90 % связей (все программы вместе)", 0.7, lambda r, e: named_alike(e)),
]


def unread(result: dict, edges: dict, known=KNOWN) -> str:
    """Почему итог читать нельзя; пустая строка — все контроли вышли."""
    bad = [text for text, rule in known if not rule(result, edges)]
    return "ИТОГ НЕ ЧИТАЕТСЯ, пока не найдена причина. Не вышло: " + "; ".join(bad) if bad else ""


def main() -> None:
    if len(sys.argv) == 1:
        print("\n".join(f"- {text};" for text, _ in KNOWN), "\n\n| № | ожидание | вероятность |\n|---|---|---|")
        for number, (text, chance, _) in enumerate(EXPECT, 1):
            print(f"| {number} | {text} | {chance:g} |".replace("0.", "0,"))
        return
    result, edges = (json.loads(Path(path).read_text()) for path in sys.argv[1:])
    print(unread(result, edges) or f"решённое устройством вышло всё: {len(KNOWN)} из {len(KNOWN)}")
    for text, rule in KNOWN:
        print("вышло   " if rule(result, edges) else "НЕ ВЫШЛО", text)
    print("верно   " if result["файлы обещаний для перепроверки не нужны"]["верно"] else "НЕВЕРНО, это в отчёт первым:", REASON)
    came = [(text, chance, rule(result, edges)) for text, chance, rule in EXPECT]
    for number, (text, chance, good) in enumerate(came, 1):
        print(f"{number}. {chance:g} {'не считается' if good is None else 'да ' if good else 'НЕТ'} {text}")
    told = [(chance, good) for _, chance, good in came if good is not None]
    print(f"сбылось {sum(good for _, good in told)} из {len(told)}, Брайер {sum((chance - good) ** 2 for chance, good in told) / len(told):.3f}")


if __name__ == "__main__":
    main()
