"""Таблицы отчёта и исходы ожиданий О1–О11 основного прогона. Написано до его данных; руками ничего не набирается и не решается.

tables.py ИТОГ.json ПАПКИ_ПРОГОНОВ… — печатает таблицы в разметке. Итог — от tally.py test.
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


def expected(whole: dict, good: list[dict], runs: list[dict], fell: dict) -> dict[str, bool]:
    """Исходы ожиданий из PREREG, §9."""
    seen = whole["сравнение"]
    return {"О1": whole["вердикт"] == "нет", "О2": whole["вердикт"] == "не решено", "О3": whole["вердикт"].startswith("да"),
            "О4": seen["промахов во сколько раз"]["точка"] < 1, "О5": seen["денег по дороге во сколько раз"]["точка"] < 1,
            "О6": whole["доля промахов"][tally.BASE] > 0.5, "О7": any(line["промахи"][tally.BASE] == 0 for line in whole["по программам"].values()),
            "О8": whole["куски в деле"]["достаточно"], "О9": sum(row["цена"] for row in runs) < 5, "О10": not fell and len(good) == len(runs) and whole["программ"] == len(tally.planned()),
            "О11": True}        # сюда доходит только опыт, который остановка пропустила


def main() -> None:
    whole, runs, fell = json.loads(Path(sys.argv[1]).read_text()), tally.load(sys.argv[2:]), tally.fallen(sys.argv[2:])
    good = [row for row in runs if row["конец"] not in tally.SPOILED]
    have, hands = {(row["программа"], row["ветвь"]): row for row in good}, whole["куски в деле"]
    seen = whole["сравнение"]
    print(f"## Итог: программ {whole['программ']}, приговор — **{whole['вердикт']}**" + (", **провал**" if whole["провал: не вернее и не дешевле"] else "") + f". Куски в деле у {hands['программ']} программ из {hands['из']}" + f". Что дальше: {whole['что дальше']}\n")
    rows = [[what, *(number(whole[key][arm] and 100 * whole[key][arm], 1) for arm in (tally.BASE, tally.OURS)), times(seen[ratio])] for what, key, ratio in
            (("промахов, %", "доля промахов", "промахов во сколько раз"), ("цена программы, центов", "цена программы", "денег во сколько раз"),
             (f"деньги по дороге, центов (программ {seen['программ с деньгами по дороге']})", "деньги по дороге", "денег по дороге во сколько раз"))]
    print(table(["среднее по программам", "простая", "с базой", "с базой во сколько раз больше, 95 %"], rows) + "\n")
    print("## По программам\n")
    rows = []
    for prog, line in sorted(whole["по программам"].items(), key=lambda one: one[1]["промахи"][tally.BASE]):
        road = line["по дороге"] or {}
        rows.append([prog, *(number(100 * line["промахи"][arm], 1) for arm in NAMES), *(number(100 * line["цена"][arm], 1) for arm in NAMES), number(100 * line["общий счёт"], 1),
                     *(number(100 * road[arm], 1) if road else "—" for arm in NAMES), ", ".join(hands["где"][prog]) or "—", *(have[prog, arm]["конец"] for arm in NAMES)])
    print(table(["программа", "промахов простая, %", "с базой", "цена простая, ц", "с базой", "общий счёт, %", "по дороге простая, ц", "с базой", "куски в деле", "чем кончила простая", "с базой"], rows) + "\n")
    print("## Промахи по мере трат, %\n")
    steps = whole["за те же деньги"]["промахи по мере трат"]
    print(table(["потрачено, центов", "простая", "с базой"], [[str(round(100 * float(cent))), *(number(100 * line[arm], 1) for arm in NAMES)] for cent, line in steps.items()]) + "\n")
    if whole["вердикт"].startswith("да"):
        found = whole["за те же деньги"]
        print("## Окупаемость\n\nбаза окупится через программ:", found["база окупится через программ"], "| промахов с базой, если её цену вычесть, %:", ", ".join(f"{how} — {number(100 * share, 1)}" for how, share in found["промахи с базой, если её цену вычесть из денег программы"].items()), "\n")
    print("## Как работали\n")
    rows = [[NAMES[arm], *(number(mean(row[key] for row in good if row["ветвь"] == arm), 1) for key in ("использовано вызовов инструментов", "счетов", "уговоров", "строк")), number(mean(len(row["пакеты"]) for row in good if row["ветвь"] == arm), 1)] for arm in NAMES]
    print(table(["ветвь", "вызовов инструментов", "счетов", "просьб продолжить", "строк в программе", "пакетов"], rows) + "\n")
    where = {}
    for prog, pieces in hands["где"].items():
        for piece in pieces:
            where.setdefault(piece, []).append(prog)
    print("## Куски\n")
    print(table(["кусок", "у скольких программ в деле", "у каких"], [[piece, str(len(progs)), ", ".join(sorted(progs))] for piece, progs in sorted(where.items(), key=lambda one: -len(one[1]))]) + "\n")
    print("подключены, но не позваны:", {row["программа"]: row["куски без дела"] for row in good if row["куски без дела"]} or "нет", "\n")
    print("## Ожидания\n")
    print(table(["№", "исход"], [[name, "да" if come else "нет"] for name, come in expected(whole, good, runs, fell).items()]) + "\n")
    print("потрачено всего, $:", round(sum(row["цена"] for row in runs), 4), "| прогонов", len(runs), "| оборвались:", whole["оборвались"] or "нет", "| сбоев стенда", len(fell), "| осуждено не последнее состояние:", len(whole["осуждено не последнее состояние"]),
          "| плёнка и прогон расходятся:", whole["открытых на плёнке и в прогоне"] or "нигде", "| плёнку осудить не вышло:", whole["плёнку осудить не вышло"] or "таких нет", "| снимков сорвалось:", whole["снимков сорвалось"] or "ни одного")


if __name__ == "__main__":
    main()
