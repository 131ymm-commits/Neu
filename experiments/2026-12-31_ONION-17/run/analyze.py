"""Разбор: правила из PLAN.md, §6, записаны здесь до первых данных. Проверка самих правил — test_analyze.py.

analyze.py ПРОГРАММА ПАПКА_С_ЧАСТЯМИ ИТОГ.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from changes import CHANGES
from checks import ASKED, RULES, piece_of
from judges import recounts
from rust_pieces import Program

OURS = ("items", "pieces")  # договоры; переходник Rust к ним мой
TRUST = {"тела": 1, "числа": 10}  # верить можно, если ложных «в порядке» не больше стольких процентов; числа почти все в одном файле, поэтому граница там грубая
CHEAPER = 2 / 3  # инструмент берём вместо правила, если ему можно верить, а повторов на треть меньше — и по времени, и по числу проверок
ADVICE = {"own": "после правки хватает проверок самого куска", "near": "после правки — проверки куска и прямых соседей",
          "rdeps": "после правки — проверки всех, кто стоит на куске", None: "графу Cargo верить нельзя"}
SAID = {"own": "только свой кусок", "near": "кусок и прямые соседи", "rdeps": "все, кто стоит"}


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
    whole, wrong = (Counter(piece_of_file(row["file"]) for row in some) for some in (broken, false))
    worst = max(wrong, key=lambda piece: wrong[piece] / whole[piece], default=None)
    missed = sum(len(set(row["failed"]) - asked[row["number"]]) for row in broken)
    failing = sum(len(row["failed"]) for row in broken)
    return {
        "сломано": len(broken), "ложное «в порядке»": len(false), "ложное, %": percent(len(false), len(broken)), "вердикт": honesty(len(false), len(broken)),
        "худший кусок": worst and [worst, wrong[worst], whole[worst]],
        "падающих не назвал, %": percent(missed, failing),
        "повтор, % проверок": percent(sum(map(len, asked.values())), len(seconds) * len(rows)),
        "повтор, % времени": round(100 * sum(seconds[c] for s in asked.values() for c in s) / (sum(seconds.values()) * len(rows)), 2),
        "сам думает, с": round(sum(row["answers"][who]["seconds"] for row in rows) / len(rows), 2),
        "где": [row["name"] for row in false],
    }


def leak(rows: list[dict], over: dict[str, set[str]]) -> dict:
    """Утечка: порчу кто-то заметил, а собственные проверки куска — нет. Куски, на которых никто не стоит, не в счёт."""
    count, where = Counter(), []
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
    return {**count, "утечка на одних примерах, %": percent(count["примеры пропустили"], whole), "утечка, %": percent(count["все свои пропустили"], whole),
            "добавили бы соседи, %": percent(count["прямой сосед"] + count["дальний сосед"], whole), "видят только архивы, %": percent(count["только архивы"], whole), "где": where}


def seen(rows: list[dict]) -> dict:
    """Кто заметил порчу: проверки, только архивы или никто."""
    caught = [row for row in rows if row["failed"]]
    archives = [row["name"] for row in rows if not row["failed"] and row["changed"]]
    return {"собрались": len(rows), "хоть одна проверка": len(caught), "только архивы": archives, "только архивы, %": percent(len(archives), len(rows)),
            "никто": [row["name"] for row in rows if not row["failed"] and not row["changed"]],
            "проверки поймали, архивы нет, %": percent(sum(not row["changed"] for row in caught), len(caught))}


def verdict_leak(examples: float, whole: float) -> str:
    if examples <= 1:
        return "хватает и примеров"
    if whole <= 1:
        return "со сверкой на многих входах обещание держит"
    return "обещание держит не до конца" if whole < 10 else "обещание проверками не удержать"


def verdict_choice(tables: dict[str, dict[str, dict]]) -> dict:
    """Какому правилу верить и есть ли инструмент, которому тоже можно верить и который дешевле на треть. tables: вид порч → кто выбирает → строка."""
    body, numbers = tables["тела"], tables["числа"]
    fine = {kind: [who for who in body if (table[who]["ложное, %"] or 0) <= TRUST[kind]] for kind, table in tables.items()}
    trusted = [who for who in fine["тела"] if who in fine["числа"]]
    rule = next((who for who in RULES if who in trusted), None)
    cheaper = [who for who in trusted if rule and who not in RULES
               and all(body[who][price] <= CHEAPER * body[rule][price] for price in ("повтор, % времени", "повтор, % проверок"))]
    return {"честны": [who for who in body if not any(table[who]["ложное «в порядке»"] for table in tables.values())], "можно верить": trusted, "правило": rule,
            "отменили числа": {who: [numbers[who][key] for key in ("ложное «в порядке»", "сломано", "худший кусок")] for who in RULES if who in fine["тела"] and who not in trusted},
            "вместо правила": cheaper, "запас до границы, порч": {kind: {who: one["сломано"] * TRUST[kind] // 100 - one["ложное «в порядке»"] for who, one in table.items()} for kind, table in tables.items()}}


def outcome(choice: dict) -> str:
    said = [ADVICE[choice["правило"]]]
    for who, (missed, broken, worst) in choice["отменили числа"].items():
        said.append(f"по телам прошло бы и «{SAID[who]}», отменили числа: мимо {missed} из {broken}, больше всего в {worst[0]}")
    if choice["вместо правила"]:
        said.append("вместо правила годится " + ", ".join(choice["вместо правила"]))
    else:  # план, §6: рядом с дешёвым правилом инструменту выиграть негде, это не находка
        said.append("инструмента выгоднее правила нет" + (", но при таком правиле ему и негде было выиграть" if choice["правило"] in ("own", "near") else ""))
    return "; ".join(said)


def piece_of_file(path: str) -> str:
    return Path(path).parts[1]


def stands_over(program: Program) -> dict[str, set[str]]:
    """Кто прямо стоит на куске."""
    return {piece: {other for other in program.cargo if piece in program.stands_on(other)} for piece in program.cargo}


def git_line(row: dict) -> dict:
    """Самый простой соперник: одна строка поверх Git — изменились проверки или их настройка, покажи человеку."""
    shown = [path for path in row["changed"] if "tests" in Path(path).parts or Path(path).parts[0] == ".config"]
    return {"ok": not shown, "ran": []}


def situations(rows: list[dict], rule: str | None) -> dict:
    """Перемены, составленные руками: проценты по ним не считаю, только кто что заметил.

    Предложение плана — выбранное правило, строка поверх Git и снимок подписи; договоры сравниваются ровно с ним.
    Вид «договор» в решение не входит: отставший договор заметит только договор, без договоров этой беды нет.
    """
    rows = [{**row, "says": {**row["says"], "git": git_line(row)}} for row in rows]
    offer = (rule or "rdeps", "git", "signature")

    def noticed(row: dict, by) -> bool:
        return any(not row["says"][who]["ok"] for who in by)

    wrong, calm = ([row for row in rows if row["kind"] in kinds] for kinds in (("ломает", "судья"), ("спокойная",)))
    spent = {who: [row["says"][who]["seconds"] for row in rows if "seconds" in row["says"][who]] for who in rows[0]["says"]}
    return {
        "таблица": {row["name"]: {"вид": row["kind"], "упало": len(row["failed"]) if row["built"] else "не собирается",
                                  **{who: ("заметил" if noticed(row, [who]) else "молчит", len(said["ran"])) for who, said in row["says"].items()}} for row in rows},
        "предложение": offer, "предложение пропустило": [row["name"] for row in wrong if not noticed(row, offer)],
        "заметили только договоры": [row["name"] for row in wrong if noticed(row, OURS) and not noticed(row, offer)],
        "не заметил никто": [row["name"] for row in wrong if not noticed(row, row["says"])],
        "лишняя тревога": {who: [row["name"] for row in calm if noticed(row, [who])] for who in rows[0]["says"]},
        "секунд на перемену, со сборкой": {who: round(sum(some) / len(some), 1) for who, some in spent.items() if some},
    }


def judges(rows: list[dict], own: dict[str, tuple[int, int]]) -> dict:
    """Судья судьи. own — поймано своими проверками и всего, по моему прогону порч; cargo-mutants считает то же сам."""
    whole = {row["piece"]: (row["caught"], row["all"]) for row in rows if not row["change"]}
    weak: dict[str, dict] = {}
    for row in rows:
        if row["change"]:
            weak.setdefault(row["change"], {})[row["piece"]] = {"было": whole[row["piece"]], "стало": (row["caught"], row["all"])}
    return {"поймано своими, всего": whole, "у меня иначе": {piece: own[piece] for piece in whole if whole[piece] != own[piece]}, "ослабленные": weak,
            "видно по числу": sorted(name for name, pieces in weak.items() if any(one["стало"][0] < one["было"][0] for one in pieces.values()))}


def needless(rows: list[dict], table: dict) -> dict:
    """Рассуждение плана: для перепроверки файлы обещаний не нужны, то же самое знают Cargo и Git. Здесь оно может провалиться."""
    other = [row["name"] for row in rows if set(row["answers"]["pieces"]["checks"]) != set(row["answers"]["near"]["checks"])]
    return {"верно": not other and not table["заметили только договоры"], "hashloom «по кускам» выбрал не то, что кусок и прямые соседи": other,
            "заметили только договоры": table["заметили только договоры"]}


def agreed(rows: list[dict]) -> tuple[list[dict], dict[str, list[str]]]:
    """По строке на порчу и всё сомнительное поимённо.

    Сомнительно то, что ответило по-разному — в двух прогонах подряд или у разных частей, каждую сотую порчу считали все, — и упавшая проверка,
    которая от куска не зависит. Не читаем, если так больше чем на 1 % порч, если разошлась сборка или ответы инструментов.
    """
    one, doubt = {}, {}
    for row in rows:
        first = one.setdefault(row["number"], row)
        if any(first.get("answers", {}).get(who, {}).get("checks") != row.get("answers", {}).get(who, {}).get("checks") for who in ASKED):
            raise SystemExit(f"инструменты в разных частях ответили по-разному: {row['name']}")
        other = set(row["shaky"])
        if row["built"]:
            other |= set(row["failed"]) - set(row["answers"]["rdeps"]["checks"])
            other |= (set(first["failed"]) ^ set(row["failed"])) | (set(first.get("changed", [])) ^ set(row.get("changed", [])))
        if other:
            doubt.setdefault(row["name"], set()).update(other)
    if len(doubt) > len(one) / 100 or any("сборка" in some for some in doubt.values()):
        raise SystemExit(f"проверки дрожат: {doubt}")
    return [one[number] for number in sorted(one)], {name: sorted(some) for name, some in doubt.items()}


def told(row: dict, doubt: dict[str, list[str]], fell: bool) -> dict:
    """Порча, где всё сомнительное считается упавшим или, наоборот, прошедшим."""
    some = doubt.get(row["name"], [])
    parts = {"failed": {name for name in some if not name.endswith(".arc")}, "changed": {name for name in some if name.endswith(".arc")}}
    return {**row, **{key: sorted(set(row[key]) | names if fell else set(row[key]) - names) for key, names in parts.items()}}


def whole_list(what: str, got: list, want: list) -> None:
    if sorted(got) != sorted(want):
        raise SystemExit(f"{what}: не дошло или лишнее — {sorted(set(got) ^ set(want)) or 'повторы'}")


def read(built: list[dict], seconds: dict[str, float], over: dict[str, set[str]]) -> dict:
    """Вопросы 1 и 2 по порчам, с которыми программа собирается."""
    kinds = {"тела": [row for row in built if row["genre"] != "Number"], "числа": [row for row in built if row["genre"] == "Number"]}
    tables = {kind: {who: tool(some, who, seconds) for who in ASKED} for kind, some in kinds.items()}
    leaks, choice = {kind: leak(some, over) for kind, some in kinds.items()}, verdict_choice(tables)
    return {
        "кто видит": {kind: seen(some) for kind, some in kinds.items()}, "выбор": tables, "решение о выборе": choice, "итог": outcome(choice),
        "утечка": leaks, "решение об утечке": verdict_leak(leaks["тела"]["утечка на одних примерах, %"], leaks["тела"]["утечка, %"]),
        "утечка по кускам": {piece: leak([row for row in kinds["тела"] if piece_of_file(row["file"]) == piece], over) for piece in over if over[piece]},
    }


def analyze(program: Path, parts: list[Path], changes: list[Path], judged: list[Path]) -> dict:
    lines = [[json.loads(line) for line in path.read_text().splitlines()] for path in parts]
    if any(part[-1].get("shaky", ["часть не закончена"]) for part in lines):
        raise SystemExit("проверки дрожат или часть не закончена")
    rows, doubt = agreed([row for part in lines for row in part if "number" in row])
    whole = lines[0][0]["mutants"]
    whole_list("порчи", [row["number"] for row in rows], list(range(whole)))
    seconds = {check: sum(part[0]["checks"][check] for part in lines) / len(lines) for check in lines[0][0]["checks"]}
    over = stands_over(Program(program))
    built, other = ([told(row, doubt, fell) for row in rows if row["built"]] for fell in (False, True))
    got, else_got = read(built, seconds, over), read(other, seconds, over)
    said = [json.loads(line) for path in changes for line in path.read_text().splitlines()]
    whole_list("перемены", [row["name"] for row in said], [change.name for change in CHANGES])
    table = situations(said, got["решение о выборе"]["правило"])
    counted = [json.loads(line) for path in judged for line in path.read_text().splitlines()]
    whole_list("пересчёты", [(row["change"], row["piece"]) for row in counted], [(change.name if change else "", piece) for change, piece in recounts(program)])
    own = {piece: [any(piece_of(check) == piece for check in row["failed"]) for row in built if row["genre"] != "Number" and piece_of_file(row["file"]) == piece] for piece in over}
    return {
        "порч": whole, "дрожали": {**doubt, **{row["name"]: row["shaky"] for row in said if row["shaky"]}},
        "решила бы дрожь": [f"{got[key]} / {else_got[key]}" for key in ("итог", "решение об утечке") if got[key] != else_got[key]],
        "подготовка, с": {step: round(sum(part[0]["prepare"][step] for part in lines) / len(lines), 1) for step in lines[0][0]["prepare"]},
        **got, "перемены": table, "файлы обещаний для перепроверки не нужны": needless(built, table),
        "судья судьи": judges(counted, {piece: (sum(caught), len(caught)) for piece, caught in own.items()}),
    }


def main() -> None:
    program, folder, out = map(Path, sys.argv[1:])
    result = analyze(program, sorted(folder.glob("onion17_mutants_*/mutants.jsonl")), sorted(folder.glob("onion17_changes_*/situations.jsonl")),
                     sorted(folder.glob("onion17_judges_*/judges.jsonl")))
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=1)[:12000])


if __name__ == "__main__":
    main()
