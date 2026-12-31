"""Счёт: промахи, цена, правила остановки и вердикт. Все правила из плана — здесь, руками ничего не решается.

tally.py room ПАПКА…            — запас, лучшая из двух простых ветвей, хватит ли места для выигрыша
tally.py look ПАПКА… --base X   — после первого повтора проверки: продолжать ли
tally.py test ПАПКА… --base X --digest ДОЛЛАРЫ — вердикт
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

# двусторонние 95 % распределения Стьюдента, степени свободы 1…30
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
       2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]
HALF, THIRD = 0.5, 2 / 3                 # сколько надо выиграть: вдвое меньше промахов или на треть дешевле
ROOM = 0.04                              # промахов меньше — выигрывать нечего
DEARER, WORSE = 1.25, 0.02               # выиграв одно, другого не потерять: цена не выше чем на четверть, промахов не больше чем на два пункта
HOPE_ERRORS, HOPE_PRICE = 0.75, 0.83     # первый повтор хуже этого по обоим счетам — дальше не платим
SPOILED = ("кошелёк", "сбой API", "отказ модели")


def load(folders: list[str]) -> tuple[list[dict], list[dict]]:
    """Прогоны и те из них, что оборвались не по вине модели: их и их пару выбрасываем."""
    rows = [json.loads(path.read_text()) for folder in folders for path in sorted(Path(folder).glob("*/run.json"))]
    return rows, [row for row in rows if row["конец"] in SPOILED]


def whole(rows: list[dict], arms: list[str]) -> list[dict]:
    """Только те пары «утилита, повтор», где целы все ветви."""
    have = defaultdict(set)
    for row in rows:
        if row["конец"] not in SPOILED:
            have[row["утилита"], row["повтор"]].add(row["ветвь"])
    return [row for row in rows if row["ветвь"] in arms and have[row["утилита"], row["повтор"]] >= set(arms)]


def missed(row: dict) -> int:
    return row["случаев"]["закрытые"] - row["верно"]["закрытые"]


def by_utility(rows: list[dict], arm: str) -> dict[str, dict]:
    """По утилите: промахи и случаи по всем повторам вместе, средняя цена."""
    found = defaultdict(list)
    for row in rows:
        if row["ветвь"] == arm:
            found[row["утилита"]].append(row)
    return {prog: {"мимо": sum(map(missed, runs)), "из": sum(row["случаев"]["закрытые"] for row in runs), "цена": mean(row["цена"] for row in runs), "повторов": len(runs)}
            for prog, runs in sorted(found.items())}


def spread(values: list[float]) -> dict[str, float]:
    """Среднее по утилитам и 95 %-ный интервал с центром в нём."""
    middle = mean(values)
    wide = T95[min(len(values) - 1, 30) - 1] * stdev(values) / math.sqrt(len(values)) if len(values) > 1 else math.inf
    return {"точка": middle, "от": middle - wide, "до": middle + wide}


def ratio(ours: list[float], base: list[float], least: float = 0.0) -> dict[str, float]:
    """Во сколько раз наша сумма по утилитам больше. Интервал — складной нож: каждая утилита по разу выбрасывается. least не даёт делить на ноль."""
    count = len(ours)
    log = [math.log((sum(ours) - one + least) / (sum(base) - other + least)) for one, other in [(0, 0), *zip(ours, base)]]
    wide = spread([count * log[0] - (count - 1) * part for part in log[1:]]) if count > 1 else {"точка": 0.0, "до": math.inf}
    half = wide["до"] - wide["точка"]
    return {name: math.exp(value) if value < 700 else math.inf for name, value in (("точка", log[0]), ("от", log[0] - half), ("до", log[0] + half))}


def compare(ours: dict[str, dict], base: dict[str, dict]) -> dict:
    """Наша ветвь против простой: во сколько раз больше доля промахов и цена, обе в среднем по утилитам, и на сколько пунктов больше доля промахов."""
    progs = sorted(set(ours) & set(base))
    shares, paid = [[[arm[prog]["мимо"] / arm[prog]["из"] for prog in progs] for arm in (ours, base)], [[arm[prog]["цена"] for prog in progs] for arm in (ours, base)]]
    return {"утилит": len(progs), "промахов во сколько раз": ratio(*shares, least=0.005), "денег во сколько раз": ratio(*paid), "доля промахов, разница": spread([one - other for one, other in zip(*shares)])}


def verdict(seen: dict) -> str:
    """да — выиграно, сколько назначено; нет — такой выигрыш исключён; иначе не решено."""
    errors, price, share = seen["промахов во сколько раз"], seen["денег во сколько раз"], seen["доля промахов, разница"]
    if errors["точка"] <= HALF and errors["до"] < 1 and price["до"] <= DEARER:
        return "да: промахов вдвое меньше"
    if price["точка"] <= THIRD and price["до"] < 1 and share["до"] <= WORSE:
        return "да: дешевле на треть"
    if errors["от"] > HALF and price["от"] > THIRD:
        return "нет"
    return "не решено"


def hopeless(seen: dict) -> bool:
    return seen["промахов во сколько раз"]["точка"] > HOPE_ERRORS and seen["денег во сколько раз"]["точка"] > HOPE_PRICE


def share(arm: dict[str, dict]) -> float:
    return mean(one["мимо"] / one["из"] for one in arm.values())


def attempts(rows: list[dict], arm: str, count: int) -> list[dict]:
    """Простая ветвь с несколькими попытками: из первых count программ берётся та, что прошла больше открытых примеров, при равенстве — первая. Платится за все."""
    found = defaultdict(list)
    for row in rows:
        if row["ветвь"] == arm:
            found[row["утилита"]].append(row)
    best = []
    for runs in found.values():
        runs = sorted(runs, key=lambda row: row["повтор"])[:count]
        chosen = max(runs, key=lambda row: (row["верно"]["открытые"], row["верно со словами"]["открытые"], -row["повтор"]))
        best.append(chosen | {"цена": sum(row["цена"] for row in runs)})
    return best


def room(rows: list[dict]) -> dict:
    rows = whole(rows, ["scratch", "crates"])
    arms = {name: by_utility(rows, name) for name in ("scratch", "crates")}
    shares = {name: share(arm) for name, arm in arms.items()}
    prices = {name: mean(one["цена"] for one in arm.values()) for name, arm in arms.items()}
    close = abs(shares["scratch"] - shares["crates"]) < 0.01
    base = min(arms, key=lambda name: prices[name] if close else shares[name])
    return {"прогонов": len(rows), "доля промахов": shares, "цена программы": prices, "crates против scratch": compare(arms["crates"], arms["scratch"]),
            "простая ветвь": base, "запас есть": shares[base] >= ROOM, "по утилитам": arms}


def test(rows: list[dict], base: str, digest: float) -> dict:
    arms = sorted({row["ветвь"] for row in rows})
    rows = whole(rows, arms)
    table = {name: by_utility(rows, name) for name in arms}
    found = {"прогонов": len(rows), "доля промахов": {name: share(arm) for name, arm in table.items()},
             "цена программы": {name: mean(one["цена"] for one in arm.values()) for name, arm in table.items()}, "по утилитам": table}
    found["база против простой"] = compare(table["kit"], table[base])
    found["вердикт"] = verdict(found["база против простой"])
    if "notes" in table:
        found["база против записки"] = compare(table["kit"], table["notes"])
        found["записка против простой"] = compare(table["notes"], table[base])
    # столько же денег простой ветви: переваривание делится на все программы, написанные с базой
    written = sum(row["ветвь"] == "kit" for row in rows)
    count = max(1, min(max(one["повторов"] for one in table[base].values()), round((found["цена программы"]["kit"] + digest / written) / found["цена программы"][base])))
    found["попыток простой ветви за те же деньги"] = count
    found["база против простой за те же деньги"] = compare(table["kit"], by_utility(attempts(rows, base, count), base))
    saved = found["цена программы"][base] - found["цена программы"]["kit"]
    found["переваривание окупится через программ"] = math.ceil(digest / saved) if saved > 0 else None
    return found


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("what", choices=["room", "look", "test"])
    ask.add_argument("folders", nargs="+")
    ask.add_argument("--base", choices=["scratch", "crates"])
    ask.add_argument("--digest", type=float, default=0.0)
    ask.add_argument("--out")
    asked = ask.parse_args()
    rows, spoiled = load(asked.folders)
    found = room(rows) if asked.what == "room" else test(rows, asked.base, asked.digest)
    if asked.what == "look":
        found = {name: found[name] for name in ("прогонов", "доля промахов", "цена программы", "база против простой")} | {"дальше": not hopeless(found["база против простой"])}
    found["оборвались"] = [f"{row['утилита']}-{row['ветвь']}-{row['повтор']}: {row['конец']}" for row in spoiled]
    text = json.dumps(found, ensure_ascii=False, indent=1)
    if asked.out:
        Path(asked.out).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
