"""Счёт: промахи, цена, правило остановки и вердикт. Все правила плана — здесь, руками ничего не решается.

tally.py room ПАПКА…                   — сколько промахов и денег у ветвей (для пробы)
tally.py look ПАПКА…                   — после первого прохода: платить ли за второй
tally.py test ПАПКА… --digest ДОЛЛАРЫ  — вердикт
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

OURS, BASE = "kit", "crates"
# двусторонние 95 % распределения Стьюдента, степени свободы 1…30
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
       2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]
HALF, THIRD = 0.5, 2 / 3                 # сколько надо выиграть: вдвое меньше промахов или на треть дешевле
DEARER, DEAREST = 1.25, 1.5              # выиграв в промахах, не переплатить: в точке не дороже чем на четверть, на краю интервала — в полтора раза
WORSE, WORST = 0.02, 0.06                # выиграв в цене, не ошибаться чаще: в точке не больше чем на 2 пункта, на краю — на 6
HOPE_ERRORS, HOPE_PRICE = 0.75, 0.83     # первый проход хуже этого по обоим счетам — за второй не платим
SPOILED = ("кошелёк", "сбой API")        # оборвалось не по вине модели: прогон и его пара в счёт не идут


def load(folders: list[str]) -> list[dict]:
    return [json.loads(path.read_text()) for folder in folders for path in sorted(Path(folder).glob("*/run.json"))]


def fallen(folders: list[str]) -> dict[str, str]:
    """Прогоны, где упал сам стенд: записи run.json у них нет."""
    return {path.parent.name: path.read_text().strip().splitlines()[-1][:300] for folder in folders for path in sorted(Path(folder).glob("*/fell.txt"))}


def pairs(rows: list[dict]) -> dict[str, list[tuple[dict, dict]]]:
    """По программе — пары «с базой, без базы» одного прохода; где целы не оба, пары нет."""
    have, found = {(row["программа"], row["ветвь"], row["повтор"]): row for row in rows if row["конец"] not in SPOILED}, defaultdict(list)
    for prog, arm, repeat in sorted(have):
        if arm == OURS and (prog, BASE, repeat) in have:
            found[prog].append((have[prog, OURS, repeat], have[prog, BASE, repeat]))
    return dict(found)


def missed(row: dict) -> float:
    """Доля закрытых случаев, которых программа не прошла."""
    return 1 - row["верно"]["закрытые"] / row["случаев"]["закрытые"]


def spread(values: list[float]) -> dict[str, float]:
    """Среднее по программам и 95 %-ный интервал с центром в нём."""
    count, middle = len(values), mean(values)
    wide = T95[min(count - 1, 30) - 1] * math.sqrt(sum((one - middle) ** 2 for one in values) / (count - 1) / count) if count > 1 else math.inf
    return {"точка": middle, "от": middle - wide, "до": middle + wide}


def beyond(ours: list[float], base: list[float], times: float) -> dict[str, float]:
    """Насколько наше больше, чем times раз чужое. Интервал ниже нуля — меньше надёжно, выше нуля — больше надёжно."""
    return spread([one - times * other for one, other in zip(ours, base)])


def ratio(ours: list[float], base: list[float]) -> dict[str, float]:
    """Во сколько раз наша средняя больше. Интервал — все отношения, которых beyond не отвергает (Филлер); если чужая средняя неотличима от нуля, верхнего края нет."""
    if not sum(base):
        return {"точка": math.inf if sum(ours) else 1.0, "от": 0.0, "до": math.inf}
    count, one, other = len(ours), mean(ours), mean(base)
    t = T95[min(count - 1, 30) - 1] ** 2 / count / (count - 1) if count > 1 else math.inf
    xx, xy, yy = (t * sum((a - ma) * (b - mb) for a, b in zip(*pair)) if count > 1 else math.inf for pair, ma, mb in (((ours, ours), one, one), ((ours, base), one, other), ((base, base), other, other)))
    square, half, free = other ** 2 - yy, one * other - xy, one ** 2 - xx
    if square <= 0:
        return {"точка": one / other, "от": 0.0, "до": math.inf}
    root = math.sqrt(max(half ** 2 - square * free, 0.0))
    return {"точка": one / other, "от": max((half - root) / square, 0.0), "до": (half + root) / square}


def compare(shares: tuple[list[float], list[float]], prices: tuple[list[float], list[float]]) -> dict:
    """Наша ветвь против простой: доли промахов и цены по программам, в каждой паре первая — наша."""
    return {"программ": len(shares[0]), "промахов во сколько раз": ratio(*shares), "денег во сколько раз": ratio(*prices),
            "доля промахов, разница": beyond(*shares, 1), "больше половины промахов": beyond(*shares, HALF), "цена, разница": beyond(*prices, 1),
            "дороже предела в точке": beyond(*prices, DEARER), "дороже предела на краю": beyond(*prices, DEAREST), "дороже двух третей": beyond(*prices, THIRD)}


def verdict(seen: dict) -> str:
    """да — выиграно, сколько назначено; нет — такой выигрыш исключён с обеих сторон; иначе не решено."""
    errors, price, gap = seen["промахов во сколько раз"]["точка"], seen["денег во сколько раз"]["точка"], seen["доля промахов, разница"]
    if errors <= HALF and gap["до"] < 0 and price <= DEARER and seen["дороже предела на краю"]["до"] < 0:
        return "да: промахов вдвое меньше"
    if price <= THIRD and seen["цена, разница"]["до"] < 0 and gap["точка"] <= WORSE and gap["до"] <= WORST:
        return "да: дешевле на треть"
    if (seen["больше половины промахов"]["от"] > 0 or seen["дороже предела в точке"]["от"] > 0) and (seen["дороже двух третей"]["от"] > 0 or gap["от"] > WORSE):
        return "нет"
    return "не решено"


def failure(seen: dict) -> bool:
    """Провал из замысла: с базой не вернее и не дешевле."""
    return seen["доля промахов, разница"]["точка"] >= 0 and seen["цена, разница"]["точка"] >= 0


def hopeless(seen: dict) -> bool:
    return seen["промахов во сколько раз"]["точка"] > HOPE_ERRORS and seen["денег во сколько раз"]["точка"] > HOPE_PRICE


def table(found: dict[str, list[tuple[dict, dict]]]) -> tuple[tuple[list[float], list[float]], tuple[list[float], list[float]]]:
    """Доли промахов и цены: по программе — среднее её проходов."""
    return tuple(tuple([mean(what(pair[side]) for pair in runs) for runs in found.values()] for side in (0, 1)) for what in (missed, lambda row: row["цена"]))


def attempts(runs: list[dict]) -> dict:
    """Несколько попыток простой ветви: берётся та, что прошла больше открытых примеров, при равенстве — первая; платится за все."""
    best = max(runs, key=lambda row: (row["верно"]["открытые"] / row["случаев"]["открытые"], -row["повтор"]))
    return best | {"цена": sum(row["цена"] for row in runs)}


def equal(found: dict[str, list[tuple[dict, dict]]], digest: float) -> dict | None:
    """Столько же денег простой ветви: переваривание делится поровну на программы, а у простой ветви две попытки. Только программы с обоими проходами."""
    twice = {prog: runs for prog, runs in found.items() if len(runs) > 1}
    if len(twice) < 2:
        return None
    plain = [attempts([base for _, base in runs]) for runs in twice.values()]
    shares = [mean(missed(ours) for ours, _ in runs) for runs in twice.values()], [missed(row) for row in plain]
    prices = [mean(ours["цена"] for ours, _ in runs) + digest / len(found) for runs in twice.values()], [row["цена"] for row in plain]
    return compare(shares, prices)


def test(rows: list[dict], digest: float) -> dict:
    found = pairs(rows)
    if not found:
        return {"пар": 0, "вердикт": "сравнивать нечего"}
    shares, prices = table(found)
    seen = compare(shares, prices)
    saved = mean(prices[1]) - mean(prices[0])
    return {"пар": sum(map(len, found.values())), "программ": len(found), "доля промахов": {OURS: mean(shares[0]), BASE: mean(shares[1])}, "цена программы": {OURS: mean(prices[0]), BASE: mean(prices[1])},
            "сравнение": seen, "вердикт": verdict(seen), "провал: не вернее и не дешевле": failure(seen), "за те же деньги, у простой две попытки": equal(found, digest),
            "переваривание окупится через программ": math.ceil(digest / saved) if saved > 0 else None,
            "по программам": {prog: {"проходов": len(runs), "промахи": {OURS: x, BASE: y}, "цена": {OURS: c, BASE: b}} for (prog, runs), x, y, c, b in zip(found.items(), *shares, *prices)}}


def room(rows: list[dict]) -> dict:
    found = defaultdict(list)
    for row in rows:
        found[row["ветвь"]].append(row)
    return {arm: {"прогонов": len(runs), "доля промахов": mean(map(missed, runs)), "цена": mean(row["цена"] for row in runs), "самая большая цена": max(row["цена"] for row in runs)} for arm, runs in found.items()}


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("what", choices=["room", "look", "test"])
    ask.add_argument("folders", nargs="+")
    ask.add_argument("--digest", type=float, default=0.0)
    ask.add_argument("--without", nargs="*", default=[], help="без этих программ: базу сделали с оглядкой на них")
    ask.add_argument("--out")
    asked = ask.parse_args()
    rows = [row for row in load(asked.folders) if row["программа"] not in asked.without]
    if asked.what == "room":
        found = room(rows)
    else:
        found = test(rows, asked.digest)
        found |= {"второй проход": not hopeless(found["сравнение"])} if asked.what == "look" and found["пар"] else {}
        planned = json.loads((Path(__file__).resolve().parent.parent / "plan.json").read_text())["проверка"]
        found["программы без пары"] = sorted(set(planned) - set(found.get("по программам", [])) - set(asked.without))
    found["оборвались"] = [f"{row['программа']}-{row['ветвь']}-{row['повтор']}: {row['конец']}, {row['ошибка']}" for row in rows if row["конец"] in SPOILED]
    found["сбой стенда"] = fallen(asked.folders)
    found["зовут другие программы"] = [f"{row['программа']}-{row['ветвь']}-{row['повтор']}" for row in rows if row["зовёт другие программы"]]
    text = json.dumps(found, ensure_ascii=False, indent=1)
    if asked.out:
        Path(asked.out).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
