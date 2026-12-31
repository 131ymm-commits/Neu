"""Разбор: правила из PLAN.md, §5, записаны здесь до первых данных. Проверка самих правил — test_analyze.py.

analyze.py ПРОГРАММА ПАПКА_С_ЧАСТЯМИ ИТОГ.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from checks import piece_of
from rust_pieces import Program

READY = ("rdeps", "affected", "impact", "assay")  # готовое, без моих переходников
OURS = ("items", "pieces")
CHEAPER = 2 / 3  # договоры окупаются для выбора проверок, если повторов на треть меньше


def percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 2) if whole else None


def honesty(false: int, broken: int) -> str:
    share = false / broken if broken else 0
    return "честен" if not false else "почти" if share <= 0.01 else "обманывает"


def tool(rows: list[dict], who: str, seconds: dict[str, float]) -> dict:
    """Как инструмент выбрал бы проверки: ложное «в порядке» — программа сломана, а ни одной падающей он не назвал."""
    broken = [row for row in rows if row["failed"]]
    asked = {row["number"]: set(row["answers"][who]["checks"]) for row in rows}
    false = [row for row in broken if not asked[row["number"]] & set(row["failed"])]
    missed = sum(len(set(row["failed"]) - asked[row["number"]]) for row in broken)
    failing = sum(len(row["failed"]) for row in broken)
    return {
        "сломано": len(broken), "ложное «в порядке»": len(false), "ложное, %": percent(len(false), len(broken)), "вердикт": honesty(len(false), len(broken)),
        "падающих не назвал, %": percent(missed, failing),
        "повтор, % проверок": percent(sum(map(len, asked.values())), len(seconds) * len(rows)),
        "повтор, % времени": round(100 * sum(seconds[c] for s in asked.values() for c in s) / (sum(seconds.values()) * len(rows)), 2),
        "сам думает, с": round(sum(row["answers"][who]["seconds"] for row in rows) / len(rows), 2),
        "где": [row["name"] for row in false],
    }


def leak(rows: list[dict], over: dict[str, set[str]]) -> dict:
    """Утечка: порчу кто-то заметил, а собственные проверки куска — нет. Куски, на которых никто не стоит, не в счёт."""
    count, where, direct_only = Counter(), [], 0
    for row in rows:
        own = piece_of_file(row["file"])
        if not over[own] or not (row["failed"] or row["changed"]):
            continue
        count["заметна"] += 1
        fell = {piece_of(check) for check in row["failed"]}
        if not any(piece_of(check) == own and "::examples " in check for check in row["failed"]):
            count["примеры пропустили"] += 1
        if own not in fell:
            seen = "прямой сосед" if fell & over[own] else "дальний сосед" if fell else "только архивы"
            count["все свои пропустили"] += 1
            count[seen] += 1
            where.append({"name": row["name"], "увидел": seen})
    whole = count["заметна"]
    return {**count, "утечка на одних примерах, %": percent(count["примеры пропустили"], whole), "утечка, %": percent(count["все свои пропустили"], whole), "где": where}


def seen(rows: list[dict]) -> dict:
    """Кто заметил порчу: проверки, только архивы или никто."""
    caught = [row for row in rows if row["failed"]]
    archives = [row["name"] for row in rows if not row["failed"] and row["changed"]]
    return {"собрались": len(rows), "хоть одна проверка": len(caught), "только архивы": archives, "только архивы, %": percent(len(archives), len(rows)),
            "никто": [row["name"] for row in rows if not row["failed"] and not row["changed"]],
            "проверки поймали, архивы нет, %": percent(sum(not row["changed"] for row in caught), len(caught))}


def verdict_leak(examples: float, sample: float) -> str:
    if examples <= 1:
        return "хватает и примеров"
    if sample <= 1:
        return "обещание с образцом держит"
    if sample >= 10:
        return "обещание проверками не удержать"
    return "образец помогает, но не до конца" if examples >= 2 * sample else "помогает любая лишняя проверка, дело не в образце"


def verdict_choice(tables: dict[str, dict[str, dict]]) -> dict:
    """tables: вид порч → инструмент → строка. Честен тот, кто честен на каждом виде порч; цена — по порчам в телах функций."""
    honest = [who for who in READY + OURS if all(table[who]["вердикт"] == "честен" for table in tables.values())]
    price = {who: tables["тела"][who]["повтор, % времени"] for who in honest}
    ready = min((who for who in honest if who in READY), key=price.get, default=None)
    ours = [who for who in honest if who in OURS and (ready is None or price[who] <= CHEAPER * price[ready])]
    return {"честны": honest, "лучший готовый": ready, "договоры окупаются": ours}


def piece_of_file(path: str) -> str:
    return Path(path).parts[1]


def stands_over(program: Program) -> dict[str, set[str]]:
    """Кто прямо стоит на куске."""
    return {piece: {other for other in program.cargo if piece in program.stands_on(other)} for piece in program.cargo}


def git_line(row: dict) -> dict:
    """Самый простой соперник: одна строка поверх Git — изменились проверки или их настройка, покажи человеку."""
    shown = [path for path in row["changed"] if "tests" in Path(path).parts or Path(path).parts[0] == ".config"]
    return {"ok": not shown, "ran": []}


def situations(rows: list[dict]) -> dict:
    """Перемены, составленные руками: проценты по ним не считаю, только кто что заметил.

    Вид «договор» в решение не входит: отставший договор заметит только договор, без договоров этой беды нет.
    """
    rows = [{**row, "says": {**row["says"], "git": git_line(row)}} for row in rows]
    table = {row["name"]: {"вид": row["kind"], "упало": len(row["failed"]) if row["built"] else "не собирается",
                           **{who: ("заметил" if not said["ok"] else "молчит", len(said["ran"])) for who, said in row["says"].items()}} for row in rows}
    wrong = [row for row in rows if row["kind"] in ("ломает", "судья")]
    noticed = {who: {row["name"] for row in wrong if not row["says"][who]["ok"]} for who in wrong[0]["says"]} if wrong else {}
    ready = set().union(*(names for who, names in noticed.items() if who not in OURS)) if noticed else set()
    ours = set().union(*(names for who, names in noticed.items() if who in OURS)) if noticed else set()
    return {"таблица": table, "заметили только договоры": sorted(ours - ready), "заметили только готовые": sorted(ready - ours),
            "не заметил никто": sorted({row["name"] for row in wrong} - ready - ours),
            "тревога на спокойной": {who: sorted(row["name"] for row in rows if row["kind"] == "спокойная" and not row["says"][who]["ok"]) for who in noticed}}


def judges(rows: list[dict], own: dict[str, tuple[int, int]]) -> dict:
    """Судья судьи. own — поймано своими проверками и всего, по моему прогону порч; cargo-mutants считает то же сам."""
    whole = {row["piece"]: (row["caught"], row["all"]) for row in rows if not row["change"]}
    weak: dict[str, dict] = {}
    for row in rows:
        if row["change"]:
            weak.setdefault(row["change"], {})[row["piece"]] = {"было": whole[row["piece"]], "стало": (row["caught"], row["all"])}
    return {"поймано своими, всего": whole, "у меня иначе": {piece: own[piece] for piece in whole if whole[piece] != own[piece]}, "ослабленные": weak,
            "видно по числу": sorted(name for name, pieces in weak.items() if any(one["стало"][0] < one["было"][0] for one in pieces.values()))}


def decide(choice: dict, table: dict) -> str:
    if choice["договоры окупаются"]:
        return "граф обещаний берём и для выбора проверок"
    if table["заметили только договоры"]:
        return "проверки выбирает готовый инструмент; обещания остаются паспортом и замком на судье"
    return "для перепроверки обещания отдельными файлами не нужны"


def analyze(program: Path, parts: list[Path], changes: list[Path], recounts: list[Path]) -> dict:
    lines = [[json.loads(line) for line in path.read_text().splitlines()] for path in parts]
    rows = sorted((row for part in lines for row in part if "number" in row), key=lambda row: row["number"])
    whole = lines[0][0]["mutants"]
    if [row["number"] for row in rows] != list(range(whole)):
        raise SystemExit(f"порч {whole}, а строк {len(rows)}: часть не дошла")
    if any(part[-1].get("shaky", ["часть не закончена"]) for part in lines):
        raise SystemExit("проверки дрожат или часть не закончена")
    checks = lines[0][0]["checks"]
    seconds = {check: sum(part[0]["checks"][check] for part in lines) / len(lines) for check in checks}
    built = [row for row in rows if row["built"]]
    kinds = {"тела": [row for row in built if row["genre"] != "Number"], "числа": [row for row in built if row["genre"] == "Number"]}
    tables = {kind: {who: tool(some, who, seconds) for who in READY + OURS} for kind, some in kinds.items() if some}
    over = stands_over(Program(program))
    leaks = {kind: leak(some, over) for kind, some in kinds.items() if some}
    result = {
        "порч": whole, "кто видит": {kind: seen(some) for kind, some in kinds.items() if some},
        "выбор": tables, "решение о выборе": verdict_choice(tables),
        "утечка": leaks, "решение об утечке": verdict_leak(leaks["тела"]["утечка на одних примерах, %"], leaks["тела"]["утечка, %"]),
        "утечка по кускам": {piece: leak([row for row in kinds["тела"] if piece_of_file(row["file"]) == piece], over) for piece in over if over[piece]},
    }
    if changes:
        said = [json.loads(line) for path in changes for line in path.read_text().splitlines()]
        result["перемены"] = situations(said)
        result["итог"] = decide(result["решение о выборе"], result["перемены"])
    if recounts:
        own = {piece: [any(piece_of(check) == piece for check in row["failed"]) for row in kinds["тела"] if piece_of_file(row["file"]) == piece] for piece in over}
        rows = [json.loads(line) for path in recounts for line in path.read_text().splitlines()]
        result["судья судьи"] = judges(rows, {piece: (sum(caught), len(caught)) for piece, caught in own.items()})
    return result


def main() -> None:
    program, folder, out = map(Path, sys.argv[1:])
    result = analyze(program, sorted(folder.glob("onion17_mutants_*/mutants.jsonl")), sorted(folder.glob("onion17_changes_*/situations.jsonl")),
                     sorted(folder.glob("onion17_judges_*/judges.jsonl")))
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=1)[:12000])


if __name__ == "__main__":
    main()
