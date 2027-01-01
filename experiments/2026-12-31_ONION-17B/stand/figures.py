"""Все числа плана и отчёта — в один файл, чтобы в тексте не было ни одного набранного руками. Из корня репозитория: python3 -B experiments/2026-12-31_ONION-17B/stand/figures.py

Чего ещё нет, того в figures.json нет.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import mean

import lot

HOME = Path(__file__).resolve().parent.parent
OUT = HOME.parent.parent / "gha_out"


def percent(part: float, whole: float = 1) -> float:
    return round(100 * part / whole, 1)


def judge(plan: dict) -> dict:
    """Чего стоит судья: живые программы, программа, которая молчит, и порченые программы."""
    seen = {prog: row for path in sorted(OUT.glob("onion17b_live*/truth_*.json")) for prog, row in json.loads(path.read_text()).items()}
    spoils = json.loads((OUT / "onion17b_mirror" / "spoils.json").read_text())
    main, bad = [prog for prog in plan["проверка"] if prog in seen], {}
    for prog, row in seen.items():
        here = row["в коробке судьи"]
        if any(here.get(key) for key in ("сбой", "не прошла оба раза", "не прошла один раз из двух")):
            bad[prog] = "не собралась" if "сбой" in here else {key: len(here[key]) for key in ("не прошла оба раза", "не прошла один раз из двух")}
    silent = {prog: percent(seen[prog]["молчащая проходит закрытых"], seen[prog]["закрытых"]) for prog in main}
    closed = sorted((seen[prog]["закрытых"], prog) for prog in main)
    return {"программ": len(main), "случаев открытых": sum(seen[prog]["открытых"] for prog in main), "случаев закрытых": sum(count for count, _ in closed), "закрытых у программы от": closed[0], "до": closed[-1],
            "живых программ прошли всё": len(seen) - len(bad), "из": len(seen), "живые с промахами": bad, "живых проверки прошли всё": sum(prog not in bad for prog in main),
            "молчащая проходит закрытых, %": dict(sorted(silent.items(), key=lambda one: -one[1])), "молчащая в среднем, %": round(mean(silent.values()), 1),
            "порчи": {prog: {"порч": row["порч"], "заметили закрытые": row["заметили закрытые"], "не заметил никто": len(row["не заметил никто"])} for prog, row in spoils.items()},
            "порч всего": sum(row["порч"] for row in spoils.values()), "замечено всего": sum(row["заметили закрытые"] for row in spoils.values())}


SHORT = {"jq_simple": "jq", "qsv_select": "qsv", "wren_cli": "wren", "giac_subset": "giac"}      # как эти программы зовут на деле
PLAIN = ("choose", "bitwise")                                                                    # обычные английские слова: считаем, только если стоят в кавычках кода


def named(plan: dict, kit: Path, judges: Path) -> dict[str, list[str]]:
    """Какие из отобранных программ названы в куске, его карточке, судье или имени: база могла делаться с оглядкой на них, и жребий их не тянет."""
    found = {}
    for path in sorted((kit / "src").glob("*.rs")):
        judge = judges / path.name
        text = path.stem.replace("_", " ") + "\n" + path.read_text(errors="replace") + (judge.read_text(errors="replace") if judge.exists() else "")
        for prog in plan["отобраны"]:
            name = re.escape(SHORT.get(prog, prog))
            if re.search(rf"`{name}\b" if prog in PLAIN else rf"(?<![\w-]){name}(?![\w-])", text, re.I):
                found.setdefault(prog, []).append(path.stem)
    return found


def base(plan: dict) -> dict | None:
    path = OUT / "onion17b_digest" / "base" / "digest.json"
    if not path.exists():
        return None
    row, kit = json.loads(path.read_text()), path.with_name("kit")
    seen = row["шаги"][row["взято после"]]["приёмка"]["куски"]
    return {"цена": round(row["потрачено"], 2), "кусков": len(row["куски"]), "куски": row["куски"], "выброшены": row["выброшены"], "взято после": row["взято после"],
            "названы из отобранных": named(plan, kit, path.with_name("judges")),
            "строк": {name: len((kit / "src" / f"{name}.rs").read_text().splitlines()) for name in row["куски"]},
            "порчи": {name: [seen[name]["замечено"], seen[name]["порч"]] for name in row["куски"] if name in seen},
            "порч меньше четырёх": [name for name in row["куски"] if name in seen and seen[name]["порч"] < 4],
            "шаги": {step: {"цена": round(one.get("цена", 0), 2), "вызовов": one.get("использовано вызовов инструментов"), "конец": one.get("конец"), "осталось": len(one["приёмка"]["остались"]), "выброшено": len(one["приёмка"]["выброшены"])} for step, one in row["шаги"].items()}}


def money() -> dict:
    spent = {path.relative_to(OUT).parts[0]: round(json.loads(path.read_text())["потрачено"], 4) for path in sorted(OUT.glob("onion17b_*/**/purse.json"))}
    return {"по заданиям": spent, "всего": round(sum(spent.values()), 2)}


def main() -> None:
    plan = json.loads((HOME / "plan.json").read_text())
    assert lot.drawn(plan).items() <= plan.items(), "plan.json не сходится со жребием"
    found = {"судья": judge(plan), "база": base(plan), "деньги": money()}
    assert found["база"] is None or sorted(found["база"]["названы из отобранных"]) == sorted(plan["названы в базе"]), "в базе названы не те программы, что записаны в plan.json"
    (HOME / "figures.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(found, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
