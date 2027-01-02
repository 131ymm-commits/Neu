"""СЛОН-01R: три описания поверх готового итога анализа. Вердиктов не дают. Придуманы и отправлены до печати итогов, см. DEVIATIONS.md.

  turn_extra.py ИТОГ.json [КУДА.json]      печатает таблицы markdown; в КУДА — те же числа целиком

1. «Бросила считать»: на какие папки приходится перевес группы — где ответ одной головы короче 40 тысяч токенов, где не короче 128 тысяч, где между ними.
   Делим по тому, что голова сделала сама, поэтому это описание, а не причина.
2. «Судья из нескольких чтений»: верна ли группа, если ту же площадку назвали 0, 1, 2 … других ветвей. Соперники — «одно число» и подогнанная уверенность группы.
3. «Голосование»: площадка, которую назвало больше ветвей. Поровну — та, чьи головы в сумме увереннее; и это поровну — та, что названа раньше по порядку ORDER.
   Соперники — лучшая ветвь набора, выбранная задним числом, и потолок: решила хоть одна.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

import old
import elephant_analyze as A
from turn_analyze import NAMES, pair, table
from turn_tables import num, show

ORDER = ("link", "turn", "one", "barelink", "bareturn", "bareone")
SETS = {"три ветви со справкой": ORDER[:3], "три ветви без справки": ORDER[3:], "все шесть ветвей": ORDER}
SIZES = (("короче 40 тысяч", 0, 40_000), ("от 40 до 128 тысяч", 40_000, 128_000), ("128 тысяч и длиннее", 128_000, 10**9))


def archive() -> dict[str, dict]:
    """Те же две ветви на 42 папках ELEPHANT-01: 32 папки проверки и 10 папок пробы."""
    before = {"one": {}, "link": {}}
    for place, span in (("test", "2001-2032"), ("pilot", "1011-1020")):
        for arm, part in table({"one": span, "link": span}, A.load(str(old.OLD / place))[0], share=1.0)[0].items():
            before[arm] |= part
    return before


def length(one: dict, group: dict) -> list[dict]:
    """Папки по длине ответа одной головы: сколько решили она и группа, сколько точных итогов."""
    seeds, rows = sorted(one.keys() & group.keys()), []
    for name, low, high in SIZES:
        some = [seed for seed in seeds if low <= one[seed]["выход"] < high]
        rows.append({"ответ одной головы": name, "папок": len(some), **{f"{what}, {who}": sum(arm[seed][key] for seed in some) for who, arm in (("одна голова", one), ("группа", group)) for what, key in (("решено", "y"), ("точных итогов", "exact"))}})
    return rows


def loss(right: dict, kind: dict) -> float:
    """Брайер судьи, который говорит только класс: вероятность папке дают остальные папки того же класса, с прибавкой одной верной и одной неверной."""
    def chance(seed):
        peers = [right[peer] for peer in right if peer != seed and kind[peer] == kind[seed]]
        return (sum(peers) + 1) / (len(peers) + 2)
    return st.mean((chance(seed) - right[seed]) ** 2 for seed in right)


def voices(arms: dict, judged: str, others: tuple) -> dict:
    """Сколько других ветвей назвали ту же площадку, что и judged, и как часто она тогда права."""
    seeds = sorted(set.intersection(*(set(arms[arm]) for arm in (judged, *others))))
    right = {seed: arms[judged][seed]["y"] for seed in seeds}
    same = {seed: sum(arms[judged][seed]["назвала"] is not None and arms[arm][seed]["назвала"] == arms[judged][seed]["назвала"] for arm in others) for seed in seeds}
    return {"папок": len(seeds), "верна при согласии": [[sum(right[seed] for seed in seeds if same[seed] == many), sum(same[seed] == many for seed in seeds)] for many in range(len(others) + 1)],
            "Брайер судьи": loss(right, same), "Брайер одного числа": loss(right, dict.fromkeys(seeds, 0))}


def elect(rows: list[dict]) -> int:
    """1, если площадка, выбранная голосованием, верна. rows — ответы ветвей в порядке ORDER."""
    named = [row for row in rows if row["назвала"] is not None]
    if not named:
        return 0
    weigh = lambda site: (sum(row["назвала"] == site for row in named), sum(row["p"] for row in named if row["назвала"] == site))
    return max(named, key=lambda row: weigh(row["назвала"]))["y"]                # max берёт первую из равных


def election(arms: dict, some: tuple) -> dict:
    seeds = sorted(set.intersection(*(set(arms[arm]) for arm in some)))
    chosen = {seed: {"y": elect([arms[arm][seed] for arm in some])} for seed in seeds}
    solved = {arm: sum(arms[arm][seed]["y"] for seed in seeds) for arm in some}
    best = max(some, key=solved.get)
    return {"папок": len(seeds), "голосование": sum(row["y"] for row in chosen.values()), "лучшая ветвь": NAMES[best], "решила": solved[best], "решила хоть одна": sum(any(arms[arm][seed]["y"] for arm in some) for seed in seeds),
            "голосование − лучшая": pair(chosen, {seed: arms[best][seed] for seed in seeds}), "цена": sum(st.mean(arms[arm][seed]["цена"] for seed in seeds) for arm in some) / 2}


def main() -> None:
    found = json.loads(Path(sys.argv[1]).read_text())
    arms, out = found["по папкам"], {}
    out["длина"] = {where: length(arms[one], arms[group]) for where, one, group in (("со справкой", "one", "link"), ("без справки", "bareone", "barelink")) if {one, group} <= arms.keys()}
    before = archive()
    out["длина"] = {"архив, со справкой": length(before["one"], before["link"]), **out["длина"]}
    show("обёртка|ответ одной головы|папок|решила одна голова|решила группа|перевес группы|точных итогов из 6: одна голова|группа", [[where, row["ответ одной головы"], str(row["папок"]), str(row["решено, одна голова"]), str(row["решено, группа"]),
          num(row["решено, группа"] - row["решено, одна голова"], 0, True), *(num(row[f"точных итогов, {who}"] / row["папок"], 1) if row["папок"] else "—" for who in ("одна голова", "группа"))] for where, rows in out["длина"].items() for row in rows])
    if set(ORDER) <= arms.keys():
        out["судья"] = {f"{NAMES[judged]}: {name}": voices(arms, judged, others) for judged, near in (("link", ORDER[1:3]), ("barelink", ORDER[4:])) for name, others in (("судят две ветви той же обёртки", near), ("судят все пять", tuple(arm for arm in ORDER if arm != judged)))}
        for name, row in out["судья"].items():                                  # тот же счёт, что в анализе, — на одном судье
            group = "barelink" if name.startswith(NAMES["barelink"] + ":") else "link"
            for arm in ORDER:
                if (known := found["второе чтение как судья группы"].get(f"{group}, судья {arm}")) and len(arms[arm]) == len(arms[group]) == row["папок"]:
                    again = {seed: arms[group][seed]["назвала"] == arms[arm][seed]["назвала"] for seed in arms[group]}
                    assert abs(loss({seed: one["y"] for seed, one in arms[group].items()}, again) - known["Брайер судьи"]) < 1e-9 and abs(row["Брайер одного числа"] - known["Брайер одного числа"]) < 1e-9, (name, arm)
        show("чей ответ и кто судит|верна группа, если согласны 0, 1, 2 … ветвей|Брайер судьи|одного числа", [[name, "; ".join(f"{good} из {many}" for good, many in row["верна при согласии"]), num(row["Брайер судьи"], 3), num(row["Брайер одного числа"], 3)] for name, row in out["судья"].items()])
        out["голосование"] = {name: election(arms, some) for name, some in SETS.items()}
        show("кто голосует|решено голосованием|лучшая ветвь набора|решила хоть одна|голосование − лучшая, 95 %|цена папки пакетом, $", [[name, f"{row['голосование']} из {row['папок']}", f"{row['лучшая ветвь']}, {row['решила']}", str(row["решила хоть одна"]),
              f"{num(row['голосование − лучшая']['разность'], 2, True)} (от {num(row['голосование − лучшая']['интервал'][0], 2, True)} до {num(row['голосование − лучшая']['интервал'][1], 2, True)})", num(row["цена"], 2)] for name, row in out["голосование"].items()])
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
