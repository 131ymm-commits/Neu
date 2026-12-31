"""Итоги первой платной пробы (28 программ, семь утилит): pilot.py ПАПКА_ПРОГОНОВ ИТОГ.json"""
from __future__ import annotations

import json
import lzma
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean


def main() -> None:
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    rows = [json.loads(path.read_text()) for path in sorted(folder.glob("*/run.json"))]
    talks = [json.loads(lzma.decompress(path.read_bytes())) for path in sorted(folder.glob("*/talk.json.xz"))]
    purse = json.loads((folder / "purse.json").read_text())
    runs = defaultdict(list)
    for row in rows:
        runs[row["утилита"], row["ветвь"]].append(row)
    progs, arms = sorted({prog for prog, _ in runs}), ("scratch", "crates")
    bad = lambda row: row["случаев"]["закрытые"] - row["верно"]["закрытые"]
    names = lambda row: {one["случай"] for one in row["промахи"] if one["сторона"] == "закрытые" and not one["вывод"]}
    assert all(len(names(row)) == bad(row) for row in rows)
    share = {arm: mean(sum(map(bad, runs[prog, arm])) / sum(row["случаев"]["закрытые"] for row in runs[prog, arm]) for prog in progs) for arm in arms}
    price = {arm: mean(row["цена"] for row in rows if row["ветвь"] == arm) for arm in arms}
    # общие промахи: сколько случаев утилиты не прошла ни одна из её четырёх программ
    common = {prog: len(set.intersection(*(names(row) for arm in arms for row in runs[prog, arm]))) for prog in progs}
    average = {prog: mean(bad(row) for arm in arms for row in runs[prog, arm]) for prog in progs}
    count = {prog: runs[prog, "scratch"][0]["случаев"]["закрытые"] for prog in progs}
    both = [[names(row) for row in runs[prog, "scratch"]] for prog in progs]
    found = {
        "программ": len(rows), "потрачено": round(purse["потрачено"], 4), "цена программы": round(mean(row["цена"] for row in rows), 4),
        "закрытых случаев": sum(row["случаев"]["закрытые"] for row in rows), "верно": sum(row["верно"]["закрытые"] for row in rows),
        "доля промахов": {arm: round(one, 4) for arm, one in share.items()}, "цена ветви": {arm: round(one, 4) for arm, one in price.items()},
        "упёрлись в предел": [f"{row['утилита']}-{row['ветвь']}-{row['повтор']}" for row in rows if row["конец"].startswith("предел")],
        "собрались": sum(row["собралась"] for row in rows), "открытые проходят не меньше чем на 80 %": sum(row["верно"]["открытые"] >= 0.8 * row["случаев"]["открытые"] for row in rows),
        "открытые проходят все": sum(row["верно"]["открытые"] == row["случаев"]["открытые"] for row in rows),
        "без единого промаха, обе программы с нуля": [prog for prog, pair in zip(progs, both) if not any(pair)],
        "без единого промаха, все четыре": [prog for prog in progs if not average[prog]],
        "промахи двух программ с нуля": {"общие": sum(len(one & other) for one, other in both), "всего разных": sum(len(one | other) for one, other in both)},
        "по утилитам": {prog: {"закрытых случаев": count[prog], "промахов в среднем": average[prog], "не прошла ни одна из четырёх": common[prog]} for prog in progs},
        "останется промахов и при безупречной базе": round(mean(common[prog] / count[prog] for prog in progs) / mean(average[prog] / count[prog] for prog in progs), 3),
        "разговоров записано": len(talks),
    }
    out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(found, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
