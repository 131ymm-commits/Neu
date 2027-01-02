"""СЛОН-01R: таблицы отчёта прямо из итога анализа, чтобы ни одно число не переписывалось рукой.

  turn_tables.py ИТОГ.json [ПАПКА_ТРАТ …]      печатает таблицы markdown; из папок берётся, сколько потрачено
"""
from __future__ import annotations

import json
import sys
from math import sqrt
from pathlib import Path

import old  # noqa: F401
from turn_analyze import NAMES, SHOWN, SIDES, checks
from turn_run import read

WORDS = {"повтор": "группа − одна голова, решено", "без справки": "то же без справки, решено", "справка": "выигрыш со справкой − без неё, точных итогов из 6", "цепочка": "цепочка − группа, решено, среднее двух обёрток"}


def num(x: float, places: int = 2, sign: bool = False) -> str:
    text = f"{x:{'+' if sign else ''}.{places}f}"
    return ("0" if float(text) == 0 else text).replace("-", "−").replace(".", ",")


def chance(p: float) -> str:
    return "меньше 0,0001" if p < 0.0001 else num(p, 4)


def share(good: int, count: int) -> tuple[float, float]:
    """Интервал Уилсона для доли, 95 %."""
    z = 1.959964
    middle, wide = (good + z * z / 2) / (count + z * z), z * sqrt(good * (count - good) / count + z * z / 4) / (count + z * z)
    return middle - wide, middle + wide


def show(head: str, rows: list[list[str]]) -> None:
    names = head.split("|")
    print("| " + " | ".join(names) + " |\n|" + "---|" * len(names))
    for row in rows:
        assert len(row) == len(names), row
        print("| " + " | ".join(row) + " |")
    print()


def unguarded(found: dict) -> list[list[str]]:
    """Те же проверки без папок, где защита модели насовсем остановила голову хоть в одной из ветвей, которые проверка сравнивает."""
    rows = []
    for name, now in found["проверки"].items():
        bad = {seed for arm in SIDES[name] for seed, row in found["по папкам"][arm].items() if row["защита"]}
        if bad:
            row = checks({arm: {seed: row for seed, row in part.items() if seed not in bad} for arm, part in found["по папкам"].items()}, json.loads((Path(__file__).parent / "plan.json").read_text())["альфа"])[name]
            rows.append([name, str(len(bad)), *(f"{num(one.get('разность', one.get('среднее')), 2, True)}, {one['итог']}" for one in (now, row))])
    return rows


def main() -> None:
    found = json.loads(Path(sys.argv[1]).read_text())
    between = lambda row, places=2: f"от {num(row['интервал'][0], places, True)} до {num(row['интервал'][1], places, True)}"
    show("проверка|что меряется|папок|на сколько|95 %|p|p по Холму|ответ", [[f"**{name}**", WORDS[name], str(row["папок"]), num(row.get("разность", row.get("среднее")), 2, True), between(row), chance(row["p"]), chance(row["p по Холму"]) if "p по Холму" in row else "—",
          ("**" + row["итог"] + "**" if row["вердикт"] else row["итог"] + " (описание)") + (f"; сама по себе видна: {', '.join(row['видна отдельно']) or 'ни там, ни там'}" if "видна отдельно" in row else "")] for name, row in found["проверки"].items()])
    show("ветвь|решено|доля, 95 %|точных итогов из 6|уверенность|Брайер|Брайер одного числа|пишет, тыс. токенов|друг за другом|цена пакетом, $", [[NAMES[arm], f"{row['решено']} из {row['папок']}", f"{num(row['доля'])} (от {num(share(row['решено'], row['папок'])[0])} до {num(share(row['решено'], row['папок'])[1])})",
          num(row["точных итогов из 6"], 1), num(row["уверенность"]), num(row["Брайер"], 3), num(row["Брайер одного числа из прошлого опыта"], 3), num(row["выход"] / 1000, 0), num(row["путь"] / 1000, 0), num(row["цена"] / 2, 3)] for arm, row in found["ветви"].items()])
    if rows := unguarded(found):
        show("проверка|папок с остановкой защитой|как считалось|без этих папок", rows)
    one = found["по папкам"]["one"].values()                                    # архивные числа названы в PREREG, §7
    show("одна голова со справкой|папок|решено|короче 40 тысяч токенов|длиннее 128 тысяч", [["в архиве", "42", "20 (0,48)", "21 (0,50)", "2 (0,05)"], ["сейчас", str(len(one)),
          *(f"{many} ({num(many / len(one))})" for many in (sum(row["y"] for row in one), sum(row["выход"] < 40_000 for row in one), sum(row["выход"] >= 128_000 for row in one)))]])
    show("пара|на сколько решает больше|95 %|только первая|только вторая|p без поправки", [[f"{NAMES[a]} − {NAMES[b]}", num(row["разность"], 2, True), between(row), str(row["только первая"]), str(row["только вторая"]), chance(row["p"])]
          for a, b in SHOWN if (row := found["описание"].get(f"{a} − {b}"))])
    show("проверка, другая мера|папок|на сколько|95 %", [[f"{name}, {'решено' if name == 'справка' else 'точных итогов из 6'}", str(row["папок"]), num(row["среднее"], 2, True), between(row)] for name, row in found["другой мерой"].items()])
    show("судья группы|совпали: группа верна|разошлись: группа верна|Брайер судьи|одного числа|уверенности группы, подогнанной|сырой", [[f"{NAMES[name.split(', судья ')[1]]} судит ветвь «{NAMES[name.split(', судья ')[0]]}»", *(f"{row[what]['группа верна']} из {row[what]['папок']}" for what in ("совпали", "разошлись")),
          *(num(row[f"Брайер {what}"], 3) for what in ("судьи", "одного числа", "подогнанной уверенности группы", "сырой уверенности группы"))] for name, row in found["второе чтение как судья группы"].items()])
    tries = found["попытки"]
    print(f"Папок во всех ветвях {found['папок']} из {found['из']}; решила хотя бы одна ветвь — {found['решила хотя бы одна ветвь']}. Вызовов оплачено {tries['попыток']}, остановлено защитой {sum(tries['остановлено защитой'].values())}, сбоев {tries['сбоев']}, лишних ответов {tries['лишних ответов']}. "
          + "; ".join(f"{NAMES[arm]}: не сосчитала {row['не сосчитала (уверенность не выше 0,2)']}, оборвано {row['оборвано']}, записок без метки {row['записок без метки']}, негодных ответов {row['негодных ответов']}, папок с остановкой защитой {row['остановлена защитой']}" for arm, row in found["ветви"].items()) + ".")
    total = 0.0
    for place in sys.argv[2:]:
        spent = sum(row.get("cost") or 0 for row in read(Path(place)))
        total += spent
        print(f"{place}: {num(spent, 4)} $")
    if sys.argv[2:]:
        print(f"Всего {num(total, 4)} $")


if __name__ == "__main__":
    main()
