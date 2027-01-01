"""Таблицы отчёта и исходы ожиданий О1–О11 основного прогона. Написано до его данных; руками ничего не набирается и не решается.

tables.py ИТОГ.json ИТОГ_БЕЗ_ДВУХ.json ПАПКИ_ПРОГОНОВ… — печатает таблицы в разметке. Итоги — от tally.py test.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import mean

import tally

NAMES = {tally.BASE: "простая", tally.OURS: "с базой"}


def number(value: float, digits: int = 2) -> str:
    return "—" if value is None else "∞" if value == float("inf") else f"{value:.{digits}f}".replace(".", ",")


def times(seen: dict) -> str:
    return f"{number(seen['точка'])} (от {number(seen['от'])} до {number(seen['до'])})"


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(row) + " |" for row in [head, ["---"] * len(head), *rows])


def expected(whole: dict, part: dict, runs: list[dict], fell: dict) -> dict[str, bool]:
    """Исходы ожиданий из PREREG, §9."""
    good = [row for row in runs if row["конец"] not in tally.SPOILED]
    ours, plain = ([row for row in good if row["ветвь"] == arm] for arm in (tally.OURS, tally.BASE))
    seen = whole["сравнение"]
    return {"О1": whole["вердикт"] == "нет", "О2": whole["вердикт"] == "не решено", "О3": whole["вердикт"].startswith("да"),
            "О4": seen["промахов во сколько раз"]["точка"] < 1, "О5": seen["денег по дороге во сколько раз"]["точка"] < 1,
            "О6": whole["доля промахов"][tally.BASE] > 0.5, "О7": any(line["промахи"][tally.BASE] == 0 for line in whole["по программам"].values()),
            "О8": sum(bool(row["куски"]) for row in ours) >= len(ours) / 2, "О9": part["вердикт"] == whole["вердикт"],
            "О10": sum(row["цена"] for row in runs) < 6, "О11": not fell and len(good) == len(runs) and len(ours) == len(plain) == 17}


def main() -> None:
    whole, part = (json.loads(Path(path).read_text()) for path in sys.argv[1:3])
    runs, fell = tally.load(sys.argv[3:]), tally.fallen(sys.argv[3:])
    have = {(row["программа"], row["ветвь"]): row for row in runs if row["конец"] not in tally.SPOILED}
    for name, found in (("по всем программам", whole), ("без jq и sed", part)):
        seen = found["сравнение"]
        print(f"## Итог {name}: программ {found['программ']}, приговор — **{found['вердикт']}**" + (", **провал**" if found["провал: не вернее и не дешевле"] else "") + "\n")
        rows = [[what, *(number(scale * found[key][arm], 1) for arm in (tally.BASE, tally.OURS)), times(seen[ratio])] for what, key, scale, ratio in
                (("промахов, %", "доля промахов", 100, "промахов во сколько раз"), ("цена программы, центов", "цена программы", 100, "денег во сколько раз"),
                 ("деньги по дороге, центов", "деньги по дороге", 100, "денег по дороге во сколько раз"))]
        print(table(["среднее по программам", "простая", "с базой", "с базой во сколько раз больше, 95 %"], rows) + "\n")
    print("## По программам\n")
    rows = []
    for prog, line in sorted(whole["по программам"].items(), key=lambda one: one[1]["промахи"][tally.BASE]):
        road = line["по дороге"] or {}
        rows.append([prog, *(number(100 * line["промахи"][arm], 1) for arm in NAMES), *(number(100 * line["цена"][arm], 1) for arm in NAMES), number(100 * line["общий счёт"], 1),
                     *(number(100 * road[arm], 1) if road else "—" for arm in NAMES), ", ".join(have[prog, tally.OURS]["куски"]) or "—", *(have[prog, arm]["конец"] for arm in NAMES)])
    print(table(["программа", "промахов простая, %", "с базой", "цена простая, ц", "с базой", "общий счёт, %", "по дороге простая, ц", "с базой", "взяты куски", "чем кончила простая", "с базой"], rows) + "\n")
    print("## Промахи по мере трат, %\n")
    steps = whole["за те же деньги"]["промахи по мере трат"]
    print(table(["потрачено, центов", "простая", "с базой"], [[str(round(100 * float(cent))), *(number(100 * line[arm], 1) for arm in NAMES)] for cent, line in steps.items() if float(cent) <= 0.2]) + "\n")
    if whole["вердикт"].startswith("да"):
        found = whole["за те же деньги"]
        print("## Окупаемость\n\nбаза окупится через программ:", found["база окупится через программ"], "| промахов с базой, если её цену вычесть:", found["промахи с базой, если её цену вычесть из денег программы"], "\n")
    print("## Как работали\n")
    rows = [[NAMES[arm], *(number(mean(row[key] for row in runs if row["ветвь"] == arm), 1) for key in ("использовано вызовов инструментов", "счетов", "уговоров", "строк"))] for arm in NAMES]
    print(table(["ветвь", "вызовов инструментов", "счетов", "просьб продолжить", "строк в программе"], rows) + "\n")
    used = {}
    for row in runs:
        for piece in row["куски"]:
            used.setdefault(piece, []).append(row["программа"])
    print("## Куски\n")
    print(table(["кусок", "в скольких программах", "в каких"], [[piece, str(len(progs)), ", ".join(sorted(progs))] for piece, progs in sorted(used.items(), key=lambda one: -len(one[1]))]) + "\n")
    print("## Ожидания\n")
    print(table(["№", "исход"], [[name, "да" if come else "нет"] for name, come in expected(whole, part, runs, fell).items()]) + "\n")
    print("потрачено всего, $:", round(sum(row["цена"] for row in runs), 4), "| прогонов", len(runs), "| сбоев стенда", len(fell), "| осуждено не последнее состояние:", len(whole["осуждено не последнее состояние"]),
          "| плёнка и прогон расходятся:", whole["открытых на плёнке и в прогоне"] or "нигде")


if __name__ == "__main__":
    main()
