"""Какие утилиты берём: правило до данных о моделях.

choose.py ИСХОДНИКИ_GNU КОНТРОЛИ.json ИТОГ.json

В проверку идёт утилита, если
1. её глава стоит в разделе руководства GNU, где утилиты читают доводы, файлы или вход и отвечают выводом (список TEXT);
2. сама GNU прошла на стенде не меньше 20 её случаев;
3. ни одна заглушка (true, false, cat) не проходит 40 % её случаев;
4. из утилит, которые GNU собирает из одного исходника, — одна, та, у которой случаев больше;
5. это не cut: его таблицу я открывал.
На остальных из тех же разделов учимся: у кого случаев от 5 до 19 и правило 3 соблюдено, и cut — на них идёт пробный прогон.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import docs

TEXT = ["Output of entire files", "Formatting file contents", "Output of parts of files", "Summarizing files", "Operating on sorted files", "Operating on fields",
        "Operating on characters", "Printing text", "Conditions", "File name manipulation", "Numeric operations"]
SEEN = "cut"


def sources(gnu: Path) -> dict[str, str]:
    """Из какого файла GNU собирает утилиту."""
    text = (gnu / "src/local.mk").read_text().replace("\\\n", " ")
    rules = dict(re.findall(r"^src_(\w+)_SOURCES = (.*)$", text, re.M))
    rules = {name: re.sub(r"\$\(src_(\w+)_SOURCES\)", lambda other: rules[other[1]], rule) for name, rule in rules.items()}
    shared = {"digest.c", "basenc.c"}  # эти два файла — целые утилиты под разными именами
    return {name: next((Path(file).name for file in rule.split() if Path(file).name in shared), f"{name}.c") for name, rule in rules.items()}


def main() -> None:
    gnu, controls, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    book, made = docs.nodes((gnu / "doc/coreutils.info").read_text(encoding="utf-8")), sources(gnu)
    twins, rows, why, family = {}, {}, {}, []
    for name, file in made.items():
        twins.setdefault(file, []).append(name)
    for row in controls:
        name, count = row["утилита"], row["прошла GNU"]
        node = book.get("sha2 utilities" if re.fullmatch(r"sha\d{3}sum", name) else f"{name} invocation")
        if not node or node["up"] not in TEXT:
            continue
        family.append(name)
        most, file = max(int(row[who].split("/")[0]) for who in ("true", "false", "cat")), made.get(name, f"{name}.c")
        if most >= 0.4 * count:
            why[name] = f"заглушка проходит {most} из {count}"
        elif count < 5:
            why[name] = f"случаев {count}"
        else:
            rows[name] = {"случаев": count, "исходник": file, "строк у GNU": len((gnu / "src" / file).read_text(errors="replace").splitlines())}
    for file in {row["исходник"] for row in rows.values()}:
        same = sorted((name for name in rows if rows[name]["исходник"] == file), key=lambda name: (-rows[name]["случаев"], name))
        for name in same[1:]:
            why[name] = f"близнец {same[0]}"
            del rows[name]
    order = sorted(rows, key=lambda name: (rows[name]["строк у GNU"], name))
    test = [name for name in order if rows[name]["случаев"] >= 20 and name != SEEN]
    learn = [name for name in order if name not in test]
    groups = [sorted(names) for names in twins.values() if len(names) > 1]
    out.write_text(json.dumps({"утилиты": {name: rows[name] for name in order}, "учимся": learn, "проверка": test, "близнецы": groups, "той же семьи": family, "не взяты": why}, ensure_ascii=False, indent=1) + "\n")
    print(f"учимся на {len(learn)}: {' '.join(learn)}; проверяем на {len(test)}: {' '.join(test)}")


if __name__ == "__main__":
    main()
