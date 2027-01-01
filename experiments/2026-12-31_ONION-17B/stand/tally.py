"""Счёт: промахи, цена и вердикт. Все правила плана — здесь, руками ничего не решается.

tally.py room ПАПКА…                                      — сколько промахов и денег у ветвей (для пробы)
tally.py used ПАПКА… --least ЧИСЛО                        — у скольких программ куски базы в деле; меньше ЧИСЛА из первых четырёх — остановка, код 4. Промахов не показывает
tally.py test ПАПКА… --digest ДОЛЛАРЫ --steps ФАЙЛЫ…      — вердикт и когда окупится база; файлы — итоги steps.py, без них не узнать, сколько потрачено по дороге
"""
from __future__ import annotations

import argparse
import json
import math
import sys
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
MANY = 100                               # на столько программ раскладывается цена базы рядом с нашими двенадцатью: двенадцать её почти наверняка не окупят
LEAST = 10                               # программ с обеими ветвями меньше — не решено: интервал по горстке программ обманчиво узок или ни о чём не говорит. То же о деньгах по дороге: они есть не у каждой программы
USED = 8                                 # кусок в деле хотя бы у стольких программ из двенадцати — вердикт говорит о кусках; меньше — о том, что модель их берёт редко
STOPPED = "ОСТАНОВКА: куски базы в деле у {программ} программ из {из} целых, а нужно {least}. Дальше денег не тратим: приговора нет, линия не закрывается, решает автор; программы с целым прогоном в следующий опыт не идут"
FAILED = "ОСТАНОВКА ИЗ-ЗА СРЫВОВ: куски базы в деле у {программ} программ из {из} целых, а нужно {least}; без целого прогона остались {lost}. О кусках ничего не известно. Дальше денег не тратим: приговора нет, линия не закрывается, решает автор; программы с целым прогоном в следующий опыт не идут"
CENTS = 27                               # дороже прогон не бывает: предел 25 центов и последний ответ
SPOILED = ("кошелёк", "сбой API", "сбой стенда")        # оборвалось не по вине модели: прогон и его пара в счёт не идут
APART = 0.05                             # последнее состояние прошло на плёнке и в прогоне настолько разную долю открытых случаев — деньгам этой программы веры нет, промахам есть


def planned(what: str = "проверка") -> list[str]:
    """Программы проверки: их вытянул жребий (lot.py). «первые» — те четыре, с которых начинается прогон."""
    return json.loads((Path(__file__).resolve().parent.parent / "plan.json").read_text())[what]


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


def name(row: dict) -> str:
    return "{программа}-{ветвь}-{повтор}".format(**row)


def films(paths: list[Path]) -> dict[str, dict]:
    """Суд по плёнке из всех заданий. Плёнку, на которой одно задание сорвалось, могло осудить другое; удались оба — в счёт первый: повторный суд удавшегося ничего не меняет."""
    found = {}
    for path in paths:
        for who, line in json.loads(path.read_text()).items():
            if who not in found or "сбой" in found[who] and "сбой" not in line:
                found[who] = line
    return found


def told(row: dict, steps: dict[str, dict]) -> dict:
    """Прогон вместе с судом по плёнке. Нашлось состояние лучше последнего — приговор берётся у него; каким оно вышло на закрытых случаях, на выбор не влияет.
    Плёнку осудить не вышло — остаётся последнее состояние: промахи программы в счёт, деньги нет."""
    if name(row) not in steps:
        raise SystemExit(f"{name(row)}: нет суда по плёнке, вердикта без него нет")
    line = steps[name(row)]
    if "сбой" in line:
        last = [row["цена"], *(row["верно"][side] / row["случаев"][side] for side in ("открытые", "закрытые"))]
        return row | {"врозь": True, "состояния": [[0.0, 0.0], last[:2]], "рекорды": [last]}
    film, here = line.get("расходится", (0, 0))
    return row | {"врозь": abs(film - here) > APART} | {what: line[what] for what in ("состояния", "рекорды")} | {what: value for what, value in line.get("приговор", {}).items() if what in ("верно", "случаев", "промахи", "куски")}


def used(rows: list[dict]) -> dict:
    """У скольких программ куски базы в деле: подключены и позваны (bench.taken)."""
    seen = {row["программа"]: sorted(row["куски"]) for row in rows if row["ветвь"] == OURS and row["конец"] not in SPOILED}
    return {"программ": sum(map(bool, seen.values())), "из": len(seen), "где": seen}


def road(row: dict, share: float) -> float:
    """Деньги по дороге: сколько было потрачено, когда проходил очередной открытый случай, — в среднем по всем случаям до счёта share.
    Один случай весит здесь один случай. Деньги до самого счёта share так не меряют: последний случай мог пройти под конец работы, а конец у обеих ветвей задан пределом денег, и экономия в таком счёте пропадает."""
    paid = passed = 0.0
    for spent, here in row["состояния"]:
        if (here := min(here, share)) > passed:
            paid, passed = paid + spent * (here - passed), here
    return paid / share if share else 0.0


def level(pair: tuple[dict, dict]) -> float:
    """Счёт, до которого дошли обе ветви. Дальше него деньги не сравнить: одна из ветвей там не была."""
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


def compare(shares: tuple[list[float], list[float]], prices: tuple[list[float], list[float]], roads: tuple[list[float], list[float]]) -> dict:
    """Наша ветвь против простой: доли промахов, цены и деньги по дороге к счёту, до которого дошли обе, по программам; в каждой паре первая — наша."""
    known, moved, roads = len(roads[0]), sum(one > 0 and other > 0 for one, other in zip(*roads)), tuple(side or [0.0] for side in roads)
    return {"программ": len(shares[0]), "программ с деньгами по дороге": known, "программ, где обе ветви сдвинулись с места": moved, "промахов во сколько раз": ratio(*shares), "денег во сколько раз": ratio(*prices), "денег по дороге во сколько раз": ratio(*roads),
            "доля промахов, разница": beyond(*shares, 1), "больше половины промахов": beyond(*shares, HALF), "по дороге, разница": beyond(*roads, 1),
            "дороже предела в точке": beyond(*prices, DEARER), "дороже предела на краю": beyond(*prices, DEAREST), "по дороге дороже двух третей": beyond(*roads, THIRD)}


def verdict(seen: dict) -> str:
    """да — выиграно, сколько назначено; нет — такой выигрыш исключён с обеих сторон; иначе не решено. «Вернее» — за те же деньги целиком, «дешевле» — по дороге к счёту, до которого дошли обе.
    Денег по дороге меньше чем у LEAST программ — они не решают ничего, решают одни промахи."""
    if seen["программ"] < LEAST:
        return "не решено"
    known = seen["программ с деньгами по дороге"] >= LEAST
    errors, price, roads, gap = seen["промахов во сколько раз"]["точка"], seen["денег во сколько раз"]["точка"], seen["денег по дороге во сколько раз"]["точка"], seen["доля промахов, разница"]
    if errors <= HALF and gap["до"] < 0 and price <= DEARER and seen["дороже предела на краю"]["до"] < 0:
        return "да: промахов вдвое меньше"
    if known and roads <= THIRD and seen["по дороге, разница"]["до"] < 0 and price <= SAME and gap["точка"] <= WORSE and gap["до"] <= WORST:
        return "да: дешевле на треть"
    if (seen["больше половины промахов"]["от"] > 0 or seen["дороже предела в точке"]["от"] > 0) and (known and seen["по дороге дороже двух третей"]["от"] > 0 or gap["от"] > WORSE):
        return "нет"
    return "не решено"


def failure(seen: dict) -> bool:
    """Провал из замысла: с базой не вернее и не дешевле. Дешевле, но заметно хуже — тоже провал: бросить работу раньше умеет и ветвь без базы.
    Объявляется только вместе с «нет»: по одним точкам он выпадал бы и там, где база удешевляет работу вдвое."""
    gap, known = seen["доля промахов, разница"]["точка"], seen["программ с деньгами по дороге"] >= LEAST
    return verdict(seen) == "нет" and gap >= 0 and (known and seen["по дороге, разница"]["точка"] >= 0 or gap > WORSE)


def closed(seen: dict, often: bool) -> bool:
    """Закрывается ли линия. Провала мало: куски должны быть в деле (often — не меньше чем у USED программ), и хотя бы у LEAST программ должно быть видно, что обе ветви сдвинулись с места:
    деньги по дороге есть, и обе прошли больше открытых случаев, чем проходит пустая программа. Иначе виноваты могут быть деньги или стенд, а не база."""
    return failure(seen) and often and seen["программ, где обе ветви сдвинулись с места"] >= LEAST


def ahead(seen: dict, often: bool) -> str:
    """Что дальше — таблица из PREREG, §6: после данных её не толкуют."""
    word = verdict(seen)
    if word == "не решено":
        return "без нового слова автора денег не трачу"
    if word != "нет":
        return "помогает база вместе с просьбой строить из готового; растить ли её, решает автор" if often else "выигрыш есть, но базе его не приписываю: её кусков в программах мало; решает автор"
    if closed(seen, often):
        return "линия закрывается"
    if failure(seen):
        return f"линия не закрывается: {f'меньше чем у {LEAST} программ видно, что обе ветви сдвинулись с места' if often else 'кусков в программах мало, и чего они стоят, неизвестно'}; решает автор"
    return "назначенного выигрыша за эти деньги не видно; закрывать ли линию, решает автор" + ("" if often else "; о самих кусках ничего не известно: их в программах мало")


def lines(found: dict[str, list[tuple[dict, dict]]]) -> dict[str, dict]:
    """По программе — среднее её проходов, у обеих ветвей. Где плёнка разошлась с прогоном, дороги нет: ни той ветви, ни другой."""
    def both(runs: list[tuple[dict, dict]], what) -> dict[str, float]:
        return {arm: mean(what(pair, side) for pair in runs) for side, arm in enumerate((OURS, BASE))}

    return {prog: {"проходов": len(runs), "промахи": both(runs, lambda pair, side: missed(pair[side])), "цена": both(runs, lambda pair, side: pair[side]["цена"]), "общий счёт": mean(map(level, runs)),
                   "по дороге": None if any(row["врозь"] for pair in runs for row in pair) else both(runs, lambda pair, side: road(pair[side], level(pair)))} for prog, runs in found.items()}


def table(about: dict[str, dict]) -> tuple[tuple[list[float], list[float]], ...]:
    """Доли промахов, цены и деньги по дороге: наши и простой ветви, по программам."""
    return tuple(tuple([line[what][arm] for line in about.values() if line[what]] for arm in (OURS, BASE)) for what in ("промахи", "цена", "по дороге"))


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
    grid = [cent / 100 for cent in range(1, CENTS + 1)]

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
    about, hands = lines(found), used([pair[0] for runs in found.values() for pair in runs])
    shares, prices, roads = table(about)
    seen = compare(shares, prices, roads)
    often = hands["программ"] >= USED
    return {"пар": sum(map(len, found.values())), "программ": len(found), "куски в деле": hands | {"достаточно": often}, "линия закрывается": closed(seen, often), "что дальше": ahead(seen, often), "доля промахов": {OURS: mean(shares[0]), BASE: mean(shares[1])}, "цена программы": {OURS: mean(prices[0]), BASE: mean(prices[1])}, "деньги по дороге": {arm: mean(side) if side else None for arm, side in zip((OURS, BASE), roads)},
            "сравнение": seen, "вердикт": verdict(seen), "провал: не вернее и не дешевле": failure(seen), "за те же деньги": payback(found, digest), "по программам": about}


def room(rows: list[dict]) -> dict:
    found = defaultdict(list)
    for row in rows:
        found[row["ветвь"]].append(row)
    return {arm: {"прогонов": len(runs), "доля промахов": mean(map(missed, runs)), "цена": mean(row["цена"] for row in runs), "самая большая цена": max(row["цена"] for row in runs)} for arm, runs in found.items()}


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("what", choices=["room", "used", "test"])
    ask.add_argument("folders", nargs="+")
    ask.add_argument("--digest", type=float, default=0.0)
    ask.add_argument("--steps", type=Path, nargs="*", default=[])
    ask.add_argument("--least", type=int, default=0)
    ask.add_argument("--out")
    asked = ask.parse_args()
    rows = load(asked.folders)
    if asked.what == "used":
        found = used(rows)
        print(json.dumps(found, ensure_ascii=False))
        if found["программ"] < asked.least:
            lost = [prog for prog in planned("первые") if prog not in found["где"]]
            print((FAILED if found["программ"] + len(lost) >= asked.least else STOPPED).format(least=asked.least, lost=", ".join(lost), **found))
            sys.exit(4)
        return
    if asked.what == "room":
        found = room(rows)
    else:
        steps = films(asked.steps)
        found = test(rows, asked.digest, steps)
        found["открытых на плёнке и в прогоне"] = {who: line["расходится"] for who, line in steps.items() if "расходится" in line}
        found["осуждено не последнее состояние"] = sorted(who for who, line in steps.items() if "приговор" in line)
        found["плёнку осудить не вышло"] = {who: line["сбой"] for who, line in steps.items() if "сбой" in line}
        found["программы без пары"] = sorted(set(planned()) - set(found.get("по программам", [])))
    found["снимков сорвалось"] = {name(row): len(row["кадров пропало"]) for row in rows if row["кадров пропало"]}
    found["оборвались"] = [f"{name(row)}: {row['конец']}, {row['ошибка']}" for row in rows if row["конец"] in SPOILED]
    found["сбой стенда"] = fallen(asked.folders)
    found["зовут другие программы"] = [name(row) for row in rows if row["зовёт другие программы"]]
    text = json.dumps(found, ensure_ascii=False, indent=1)
    if asked.out:
        Path(asked.out).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
