"""Таблицы случаев GNU: прочесть, разделить на открытые и закрытые, сравнить ответы программы с ожидаемыми."""
from __future__ import annotations

import base64
import json
import random
from collections import defaultdict
from pathlib import Path


def load(path: Path) -> dict[str, list[dict]]:
    """Случаи по утилитам. У случая есть имя семьи: файл доводом, файл на входе и канал — три вида одного случая."""
    found = defaultdict(list)
    for line in path.read_text().splitlines():
        case = json.loads(line)
        if "unsupported" not in case:
            case["key"] = f"{case['table']}/{case['id']}"
            found[case["prog"]].append(case)
    for cases in found.values():
        keys = {case["key"] for case in cases}
        assert len(keys) == len(cases), "два случая с одним именем"
        for case in cases:
            short = case["key"][:-2]
            case["family"] = short if case["key"][-2:] in (".r", ".p") and short in keys else case["key"]
    return dict(found)


def bare(case: dict) -> dict:
    """Что от случая видит коробка: только вход."""
    return {name: case[name] for name in ("key", "id", "prog", "before", "args", "files", "env", "gone", "subst")}


def compare(case: dict, got: dict) -> dict[str, bool]:
    """main — вывод и код выхода; full — ещё и слова об ошибке."""
    main = not got["late"] and got["code"] == case["exit"] and got["out"] == case["out"]
    return {"main": main, "full": main and got["err"] == case["err"]}


def families(cases: list[dict], got: dict[str, dict]) -> dict[str, dict[str, bool]]:
    """Случай верен, если верны все его виды."""
    found: dict[str, dict[str, bool]] = {}
    for case in cases:
        good, seen = compare(case, got[case["key"]]), found.setdefault(case["family"], {"main": True, "full": True})
        for what in good:
            seen[what] &= good[what]
    return found


def split(prog: str, cases: list[dict], count: int) -> tuple[list[dict], list[dict]]:
    """Открытые случаи, которые видит пишущий, и закрытые, по которым судят. Семья целиком на одной стороне."""
    names = sorted({case["family"] for case in cases})
    shown = set(random.Random(f"ONION-17B/{prog}").sample(names, min(count, len(names) // 3)))
    return [case for case in cases if case["family"] in shown], [case for case in cases if case["family"] not in shown]


def text(data: str, most: int = 2000) -> str:
    """Байты словами: управляющие знаки и не UTF-8 видны как \\xNN."""
    seen = base64.b64decode(data).decode("utf-8", "backslashreplace")
    seen = "".join(letter if letter in "\n\t" or letter.isprintable() else f"\\x{ord(letter):02x}" for letter in seen)
    return seen if len(seen) <= most else seen[:most] + f"… [{len(seen) - most} more characters are not shown]"
