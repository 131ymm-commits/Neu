"""Счёт: промахи, цена и вердикт. Все правила плана — здесь, руками ничего не решается.

tally.py room ПАПКА…                                      — сколько промахов и денег у ветвей (для пробы)
tally.py test ПАПКА… --digest ДОЛЛАРЫ --steps ФАЙЛЫ…      — вердикт и когда окупится база; файлы — итоги steps.py, без них деньги до одного и того же счёта не узнать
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
SAME = 1.05                              # выиграв в деньгах, не потратить больше за всю работу; 5 % — запас на последний ответ, он оплачивается целиком
WORSE, WORST = 0.02, 0.06                # выиграв в цене, не ошибаться чаще: в точке не больше чем на 2 пункта, на краю — на 6
MANY = 100                               # на столько программ раскладывается цена базы рядом с нашими семнадцатью: на семнадцать её не хватит заведомо, она стоит почти столько же, сколько вся работа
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


def told(row: dict, steps: dict[str, dict]) -> dict:
    """Прогон вместе с судом по плёнке. Нашлось состояние лучше последнего — приговор берётся у него; каким оно вышло на закрытых случаях, на выбор не влияет."""
    who = "{программа}-{ветвь}-{повтор}".format(**row)
    if who not in steps:
        raise SystemExit(f"{who}: нет суда по плёнке, вердикта без него нет")
    return row | {name: steps[who][name] for name in ("состояния", "рекорды")} | {name: value for name, value in steps[who].get("приговор", {}).items() if name in ("верно", "случаев", "промахи")}


def reached(row: dict, share: float) -> float:
    """Сколько потрачено к тому времени, когда открытых случаев впервые прошло не меньше share."""
    return min(spent for spent, here in row["состояния"] if here >= share - 1e-9)


def level(pair: tuple[dict, dict]) -> float:
    """Счёт, до которого дошли обе ветви. По нему и сравниваются деньги: так хвост после лучшего счёта и то, что одна ветвь ушла дальше, цены не искажают."""
    return min(max(here for _, here in row["состояния"]) for row in pair)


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


def compare(shares: tuple[list[float], list[float]], prices: tuple[list[float], list[float]], ready: tuple[list[float], list[float]]) -> dict:
    """Наша ветвь против простой: доли промахов, цены и деньги до счёта, до которого дошли обе, по программам; в каждой паре первая — наша."""
    return {"программ": len(shares[0]), "промахов во сколько раз": ratio(*shares), "денег во сколько раз": ratio(*prices), "денег до общего счёта во сколько раз": ratio(*ready),
            "доля промахов, разница": beyond(*shares, 1), "больше половины промахов": beyond(*shares, HALF), "до общего счёта, разница": beyond(*ready, 1),
            "дороже предела в точке": beyond(*prices, DEARER), "дороже предела на краю": beyond(*prices, DEAREST), "до общего счёта дороже двух третей": beyond(*ready, THIRD)}


def verdict(seen: dict) -> str:
    """да — выиграно, сколько назначено; нет — такой выигрыш исключён с обеих сторон; иначе не решено. «Вернее» — за те же деньги целиком, «дешевле» — по деньгам до счёта, до которого дошли обе."""
    errors, price, ready, gap = seen["промахов во сколько раз"]["точка"], seen["денег во сколько раз"]["точка"], seen["денег до общего счёта во сколько раз"]["точка"], seen["доля промахов, разница"]
    if errors <= HALF and gap["до"] < 0 and price <= DEARER and seen["дороже предела на краю"]["до"] < 0:
        return "да: промахов вдвое меньше"
    if ready <= THIRD and seen["до общего счёта, разница"]["до"] < 0 and price <= SAME and gap["точка"] <= WORSE and gap["до"] <= WORST:
        return "да: дешевле на треть"
    if (seen["больше половины промахов"]["от"] > 0 or seen["дороже предела в точке"]["от"] > 0) and (seen["до общего счёта дороже двух третей"]["от"] > 0 or gap["от"] > WORSE):
        return "нет"
    return "не решено"


def failure(seen: dict) -> bool:
    """Провал из замысла: с базой не вернее и не дешевле. Дешевле, но заметно хуже — тоже провал: бросить работу раньше умеет и ветвь без базы."""
    gap = seen["доля промахов, разница"]["точка"]
    return gap >= 0 and (seen["до общего счёта, разница"]["точка"] >= 0 or gap > WORSE)


def table(found: dict[str, list[tuple[dict, dict]]]) -> tuple[tuple[list[float], list[float]], ...]:
    """Доли промахов, цены и деньги до общего счёта: по программе — среднее её проходов."""
    return tuple(tuple([mean(what(pair, side) for pair in runs) for runs in found.values()] for side in (0, 1))
                 for what in (lambda pair, side: missed(pair[side]), lambda pair, side: pair[side]["цена"], lambda pair, side: reached(pair[side], level(pair))))


def payback(found: dict[str, list[tuple[dict, dict]]], digest: float) -> dict:
    """Когда окупится база. Каждую программу останавливаем раньше и смотрим, что к тому времени было готово; обе ветви меряются одинаково: наименьшие деньги, за которые ветвь доходит до того, с чем простая кончила.
    Доказательной силы у числа программ нет: у бесполезной базы оно находится почти в половине миров. Читать его — только при «да»."""
    def by(row: dict, money: float) -> float:
        """Промахи программы, если остановить её, потратив money: судится лучшее из состояний, какие к тому времени были. Доработала до конца — её настоящий итог."""
        if money >= row["цена"]:
            return missed(row)
        ready = [1 - closed for spent, _, closed in row["рекорды"] if spent <= money]
        return ready[-1] if ready else 1.0

    ours, base = ([pair[side] for runs in found.values() for pair in runs] for side in (0, 1))
    full, paid = mean(map(missed, base)), mean(row["цена"] for row in base)
    grid = [cent / 100 for cent in range(1, 18)]

    def least(rows: list[dict]) -> float:
        """Сколько денег на программу хватает ветви, чтобы промахов стало не больше full."""
        return min((mean(min(row["цена"], money) for row in rows) for money in grid if mean(by(row, money) for row in rows) <= full + 1e-9), default=math.inf)

    saved = least(base) - least(ours)
    return {"промахи по мере трат": {f"{money:.2f}": {OURS: mean(by(row, money) for row in ours), BASE: mean(by(row, money) for row in base)} for money in grid},
            "промахи простой ветви в конце": full, "промахи с базой, если её цену вычесть из денег программы": {f"база на {count} программ": mean(by(row, paid - digest / count) for row in ours) for count in (len(ours), MANY)},
            "база окупится через программ": math.ceil(round(digest / saved, 6)) if saved > 0 else None}


def test(rows: list[dict], digest: float, steps: dict[str, dict]) -> dict:
    found = pairs([told(row, steps) for row in rows if row["конец"] not in SPOILED])
    if not found:
        return {"пар": 0, "вердикт": "сравнивать нечего"}
    shares, prices, ready = table(found)
    seen = compare(shares, prices, ready)
    return {"пар": sum(map(len, found.values())), "программ": len(found), "доля промахов": {OURS: mean(shares[0]), BASE: mean(shares[1])}, "цена программы": {OURS: mean(prices[0]), BASE: mean(prices[1])}, "деньги до общего счёта": {OURS: mean(ready[0]), BASE: mean(ready[1])},
            "сравнение": seen, "вердикт": verdict(seen), "провал: не вернее и не дешевле": failure(seen), "за те же деньги": payback(found, digest),
            "по программам": {prog: {"проходов": len(runs), "промахи": {OURS: x, BASE: y}, "цена": {OURS: c, BASE: b}, "до общего счёта": {OURS: d, BASE: e}, "общий счёт": mean(map(level, runs))} for (prog, runs), x, y, c, b, d, e in zip(found.items(), *shares, *prices, *ready)}}


def room(rows: list[dict]) -> dict:
    found = defaultdict(list)
    for row in rows:
        found[row["ветвь"]].append(row)
    return {arm: {"прогонов": len(runs), "доля промахов": mean(map(missed, runs)), "цена": mean(row["цена"] for row in runs), "самая большая цена": max(row["цена"] for row in runs)} for arm, runs in found.items()}


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("what", choices=["room", "test"])
    ask.add_argument("folders", nargs="+")
    ask.add_argument("--digest", type=float, default=0.0)
    ask.add_argument("--steps", type=Path, nargs="*", default=[])
    ask.add_argument("--without", nargs="*", default=[], help="без этих программ: базу сделали с оглядкой на них")
    ask.add_argument("--out")
    asked = ask.parse_args()
    rows = [row for row in load(asked.folders) if row["программа"] not in asked.without]
    if asked.what == "room":
        found = room(rows)
    else:
        steps = {who: line for path in asked.steps for who, line in json.loads(path.read_text()).items()}
        found = test(rows, asked.digest, steps)
        planned = json.loads((Path(__file__).resolve().parent.parent / "plan.json").read_text())["проверка"]
        found["плёнка расходится с прогоном"] = {who: line["расходится"] for who, line in steps.items() if "расходится" in line}
        found["осуждено не последнее состояние"] = sorted(who for who, line in steps.items() if "приговор" in line)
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
