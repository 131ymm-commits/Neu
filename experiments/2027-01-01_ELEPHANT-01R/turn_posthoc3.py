"""СЛОН-01R: третий разбор после итогов — по второму чтению отчёта. Вердикта не меняет, в реестр вердиктом не идёт.

  turn_posthoc3.py ИТОГ.json ПЕРВЫЙ_РАЗБОР.json ВТОРОЙ_РАЗБОР.json КУДА.json

1. Два счёта одной папки, ещё раз: сколько чисел верны и без судьи; когда неверны оба счёта, совпадают ли они. Пары — из всех прогонов длинной папки,
   а не только из одного опыта.
2. Какими ошибками ошибается группа: сколько неверных итогов — это правда без ровно одной записки, и сколько вышло бы случайно.
3. О чём судья молчит: сколько чисел не подтверждено, где они, и верен ли выбор группы, когда подтверждён итог выбранной площадки.
4. Голосование, ещё раз: разброс и два соперника, которых в первом расчёте не было. Одна голова голосует только длинными ответами; чтение по очереди
   голосует своими ответами из первой пробы (десять папок, без справки). Разброс: прогонам и папкам даются случайные веса (байесовский бутстреп) —
   повтор папки в выборке создал бы ложные совпадения.
5. Ещё один дешёвый соперник: одну голову переспрашивают, пока не ответит длинно.
6. Мощность при наименьшем интересном выигрыше, 0,15, и хватит ли денег на столько папок.
7. Следующий опыт, который предлагает отчёт: чтение по очереди на тех же 76 папках, рядом с готовыми ответами группы и одной головы.
   Что увидят две проверки пар, каждая на уровне 0,025, при разной доле решённых; прогноз — по девяти папкам из десяти в первой пробе,
   все доли заранее равновероятны. Исходы ветвей на одной папке считаются независимыми: у группы с одной головой так и вышло.
"""
from __future__ import annotations

import gzip
import json
import random
import statistics as st
import sys
from collections import Counter
from functools import cache
from math import comb, exp, lgamma, log
from pathlib import Path

import old
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
from turn_analyze import load, table
from turn_posthoc import PLACES, SHORT, ballot, case, numbers, passes
from turn_posthoc2 import LEFT
from turn_run import WORLD
from turn_tables import num, show

GROUP, ALONE, TURN, PARTS = "44|link:medium|chair", "44|one:high|1", "44|turn:medium|end", "44|parts:high|1"


def compare(pairs: list[tuple[dict, dict]], fill: int) -> dict:
    """Площадка за площадкой. Каждая пара — два счёта: {зерно: {площадка: число}}."""
    sums, wrong, folders = Counter(), [], set()
    for first, second in pairs:
        for seed in sorted(first.keys() & second.keys()):
            folders.add(seed)
            for site, truth in case(seed, fill)["truth"].items():
                one, two = first[seed].get(site), second[seed].get(site)
                if one is None or two is None:
                    continue
                same, bad = one == two, one != truth and two != truth
                sums.update({"сверено": 1, "верен первый": one == truth, "верен второй": two == truth, "совпали": same, "из них верны": same and one == truth, "неверны оба": bad, "из них совпали": same and bad})
                if same and bad:
                    wrong.append([seed, site, one, truth])
    return {"папок": len(folders)} | {name: sums[name] for name in ("сверено", "верен первый", "верен второй", "совпали", "из них верны", "неверны оба", "из них совпали")} | {"ложные совпадения": wrong[:6]}


@cache
def least(both: int, level: float) -> int:
    """Наименьший перевес, с которым точная проверка пар проходит при стольких несовпавших папках."""
    return next((more for more in range(both + 1) if 2 * more > both and A.mcnemar(more, both - more) < level), both + 1)


def seen(count: int, up: float, down: float, level: float = 0.025) -> float:
    """Вероятность, что первая ветвь победит: up — доля папок, где решила только она, down — где только вторая."""
    total = 0.0
    for both in range(count + 1):
        for more in range(least(both, level), both + 1):
            less = both - more
            total += exp(lgamma(count + 1) - lgamma(more + 1) - lgamma(less + 1) - lgamma(count - both + 1) + more * log(up) + less * log(down) + (count - both) * log(1 - up - down))
    return total


def main() -> None:
    found, first, second = (json.loads(Path(name).read_text()) for name in sys.argv[1:4])
    out: dict = {}
    archive = A.load(str(old.OLD / "pilot"))[0] | A.load(str(old.OLD / "test"))[0]
    now, bare, stand = (load([old.REPO / "gha_out" / f"elephant01r_{name}"])[0] for name in ("main", "pilot", "stand"))
    with gzip.open(old.REPO / "experiments/2026-12-25_ELEPHANT-02/test/calls.jsonl.gz", "rt", encoding="utf-8") as lines:
        later = {row["key"]: row for row in map(json.loads, lines) if row["status"] == "ответ"}
    groups, heads = [[told for told in (numbers(rows, name) for rows in (archive, stand, bare, now)) if told] for name in (GROUP, ALONE)]
    across = lambda some: [(one, two) for at, one in enumerate(some) for two in some[at + 1:] if one.keys() & two.keys()]
    low = [numbers(archive, f"12|one:low|{copy}") for copy in (1, 2, 3, 4)]
    chairs = {cut: [numbers(later, f"1|{cut}:medium|{role}") for role in ("none1", "none2")] for cut in ("link", "order")}
    sets = {"группа и одна голова, один опыт": ([(numbers(rows, GROUP), numbers(rows, ALONE)) for rows in (archive, now)], 44),
            "группа и одна голова, все прогоны": ([(one, two) for one in groups for two in heads if one.keys() & two.keys()], 44),
            "одинаковые чтения: группа дважды": (across(groups), 44), "одинаковые чтения: одна голова дважды": (across(heads), 44), "одинаковые чтения вместе": (across(groups) + across(heads), 44),
            "все пары чтений длинной папки": (across([told for told in (numbers(rows, name) for rows in (archive, stand, bare, now) for name in (GROUP, ALONE, TURN, PARTS)) if told]), 44),
            "по очереди и остальные чтения": ([(numbers(bare, TURN), two) for two in [*groups, *heads, numbers(bare, PARTS)] if numbers(bare, TURN).keys() & two.keys()], 44),
            "два председателя, записки одни, связи целы": ([tuple(chairs["link"])], 1), "два председателя, записки одни, связи разрезаны": ([tuple(chairs["order"])], 1),
            "четыре копии одной головы, низкое усилие": (across(low), 12)}
    out["два счёта"] = {name: compare(*what) for name, what in sets.items()}
    columns = ("папок", "сверено", "верен первый", "верен второй", "совпали", "из них верны", "неверны оба", "из них совпали")
    show("два счёта одной папки|" + "|".join(columns), [[name, *(str(row[what]) for what in columns)] for name, row in out["два счёта"].items()])
    for name in ("группа и одна голова, все прогоны", "одинаковые чтения вместе"):
        print(f"{name}, ложные совпадения: " + "; ".join(f"папка {seed}, {site}: назвали {num(one, 0)}, верно {num(truth, 0)}" for seed, site, one, truth in out["два счёта"][name]["ложные совпадения"]) + ".")

    told, misses = numbers(now, GROUP), []
    for seed in sorted(told):
        parts = {site: [memo["value"] for memo in case(seed, 44)["memos"] if memo.get("site") == site and memo["value"]] for site in case(seed, 44)["truth"]}
        misses += [(truth - told[seed][site], parts[site]) for site, truth in case(seed, 44)["truth"].items() if told[seed].get(site) is not None and told[seed][site] != truth]
    chance, shuffled = random.Random("СЛОН-01R, одна записка"), []
    gaps = [gap for gap, _ in misses]
    for _ in range(2000):
        chance.shuffle(gaps)
        shuffled.append(sum(gap in parts for gap, (_, parts) in zip(gaps, misses)))
    out["ошибки группы"] = {"неверных итогов": len(misses), "правда без одной записки": sum(gap in parts for gap, parts in misses), "случайно": st.mean(shuffled), "разных сумм у площадки": st.mean(len(set(parts)) for _, parts in misses)}
    row = out["ошибки группы"]
    print(f"\nГруппа сейчас: неверных итогов {row['неверных итогов']}; правда без ровно одной записки — {row['правда без одной записки']}, случайно вышло бы {num(row['случайно'], 0)}; разных сумм у площадки в среднем {num(row['разных сумм у площадки'], 0)}.")

    sides = {"сейчас": (now, found["по папкам"])}
    texts = {place: A.load(str(old.OLD / place))[0] for place in ("pilot", "test")}
    was = [table({"one": span, "link": span}, texts[place], share=1.0)[0] for place, span in PLACES.values()]
    sides["обе прежние"] = (archive, {arm: {str(seed): row for part in was for seed, row in part[arm].items()} for arm in ("one", "link")})
    out["о чём молчит"] = {}
    for name, (rows, part) in sides.items():
        one, two, sums = numbers(rows, GROUP), numbers(rows, ALONE), Counter()
        for seed in sorted(one.keys() & two.keys()):
            truth = case(seed, 44)["truth"]
            same = [site for site in truth if one[seed].get(site) is not None and one[seed].get(site) == two[seed].get(site)]
            long, pick = part["one"][str(seed)]["выход"] >= SHORT, part["link"][str(seed)]
            sums.update({"папок": 1, "чисел": sum(one[seed].get(site) is not None and two[seed].get(site) is not None for site in truth), "подтверждено": len(same), "подтверждено при длинном ответе": len(same) * long, "папок без подтверждённых": not same,
                         "итог выбранной подтверждён": pick["назвала"] in same, "и выбор верен": pick["назвала"] in same and pick["y"]})
        out["о чём молчит"][name] = dict(sums)
    out["о чём молчит"]["вместе"] = {what: sum(out["о чём молчит"][name].get(what, 0) for name in sides) for what in out["о чём молчит"]["сейчас"]}
    show("группа и одна голова, один опыт|" + "|".join(out["о чём молчит"]["вместе"]), [[name, *(str(int(value)) for value in row.values())] for name, row in out["о чём молчит"].items()])

    ranked = {seed: sorted(case(seed, 44)["truth"], key=case(seed, 44)["truth"].get, reverse=True) for seed in [*range(1011, 1021), *range(5001, 5077)]}
    goals = [[case(seed, 44)["truth"][site] for site in ranked[seed]] for seed in range(5001, 5077)]
    def errors(rows: dict, name: str, span: range, longs: dict | None = None) -> list:
        """Промахи каждого прогона по шести местам, лучшая площадка первой; None вместо короткого ответа, если нужны только длинные."""
        said = numbers(rows, name)
        return [(seed, None if longs and longs[str(seed)]["выход"] < SHORT else [said[seed].get(site, 0.0) - case(seed, 44)["truth"][site] for site in ranked[seed]]) for seed in span if seed in said]
    mine, trial = range(5001, 5077), range(1011, 1021)
    ones = errors(now, ALONE, mine, found["по папкам"]["one"])
    ways = {"группа, четыре раза": (errors(now, GROUP, mine), 4), "одна голова, пять раз": (errors(now, ALONE, mine), 5), "одна голова, пять раз, короткие ответы не в счёт": (ones, 5),
            "по очереди, один раз, без справки": (errors(bare, TURN, trial), 1), "по очереди, три раза, без справки": (errors(bare, TURN, trial), 3),
            "группа, один раз, без справки": (errors(bare, GROUP, trial), 1), "группа, четыре раза, без справки": (errors(bare, GROUP, trial), 4)}
    def election(pool: list, many: int, weight: list[float], targets: list[int]) -> tuple[float, float]:
        """Доля решённых и точных итогов: папке с номером из targets достаётся many разных прогонов с весами weight."""
        hits = exact = 0
        picks = iter(chance.choices(range(len(pool)), weight, k=len(targets) * many * 4))
        for goal in targets:
            some: list[int] = []
            while len(some) < many:
                run = next(picks, None)
                run = chance.choices(range(len(pool)), weight)[0] if run is None else run
                if run not in some:
                    some.append(run)
            runs = [[value + shift for value, shift in zip(goals[goal], pool[run][1])] for run in some if pool[run][1] is not None] or [[0.0] * 6]      # все ответы короткие — выбор наугад
            final, _ = ballot(runs)
            hits += final.index(max(final)) == 0 if any(final) else 1 / 6
            exact += sum(one == two for one, two in zip(final, goals[goal]))
        return hits / len(targets), exact / len(targets)
    chance, points, spread = random.Random("СЛОН-01R, разброс голосования"), {}, {name: [] for name in ways}
    for name, (pool, many) in ways.items():
        points[name] = election(pool, many, [1.0] * len(pool), list(range(76)) * 400)
    for name, row in (("группа, четыре раза", first["голосование, прикидка"]["4"]), ("одна голова, пять раз", second["голосование одной головы, прикидка"]["5"])):     # эти две уже посчитаны прежними разборами: беру их числа
        assert abs(points[name][0] - row["решено"]) < 0.015, (name, points[name], row)
        points[name] = (row["решено"], row["точных"])
    once = {seed: found["по папкам"]["one"][str(seed)]["y"] for seed in mine}
    points["одна голова, один раз"], spread["одна голова, один раз"] = (st.mean(once.values()), st.mean(row["exact"] for row in found["по папкам"]["one"].values())), []
    for _ in range(300):
        folder = {seed: chance.expovariate(1) for seed in mine}
        probe = {seed: chance.expovariate(1) for seed in trial}
        targets = chance.choices(range(76), list(folder.values()), k=800)
        for name, (pool, many) in ways.items():
            spread[name].append(election(pool, many, [(folder if seed in folder else probe)[seed] for seed, _ in pool], targets)[0])
        spread["одна голова, один раз"].append(sum(folder[seed] * once[seed] for seed in mine) / sum(folder.values()))
    out["голосование: разброс"], rows = {}, []
    for first_way, second_way in (*((name, None) for name in points), ("группа, четыре раза", "одна голова, один раз"), ("группа, четыре раза", "одна голова, пять раз"), ("группа, четыре раза", "одна голова, пять раз, короткие ответы не в счёт"), ("по очереди, три раза, без справки", "группа, четыре раза, без справки")):
        value = points[first_way][0] - (points[second_way][0] if second_way else 0)
        drawn = [one - two for one, two in zip(spread[first_way], spread[second_way])] if second_way else spread[first_way]
        name, half = first_way + (f" − {second_way}" if second_way else ""), 1.96 * st.stdev(drawn)
        out["голосование: разброс"][name] = {"решено": value, "интервал": [value - half, value + half]} | ({} if second_way else {"точных": points[first_way][1]})
        rows.append([name, num(value, 2, bool(second_way)), f"от {num(value - half, 2, bool(second_way))} до {num(value + half, 2, bool(second_way))}", "" if second_way else num(points[first_way][1], 1)])
    show("расчёт на готовых ответах|решено|95 %|точных итогов", rows)
    probe = table({arm: "1011-1020" for arm in ("turn", "link")}, bare)[0]
    out["цена без справки"] = {arm: st.mean(row["цена"] for row in some.values()) / 2 for arm, some in probe.items()}
    print("Цена папки пакетом, без справки: " + "; ".join(f"{who} {num(out['цена без справки'][arm], 3)} $" for arm, who in (("turn", "по очереди"), ("link", "группа"))) + ".\n")

    out["до первого длинного"], rows = {}, []
    for name, parts in (("сейчас", [sides["сейчас"][1]["one"]]), ("оба опыта", [part["one"] for _, part in sides.values()])):
        every = [row for part in parts for row in part.values()]
        longs, shorts = ([row for row in every if (row["выход"] >= SHORT) == kind] for kind in (True, False))
        bill = lambda some: st.mean(row["вход"] * 0.05 + row["выход"] * 0.25 for row in some) / 1e6
        tries = len(shorts) / len(longs)
        out["до первого длинного"][name] = row = {"решено": st.mean(row["y"] for row in longs), "папок": len(longs), "точных": st.mean(row["exact"] for row in longs), "цена без надбавки": tries * bill(shorts) + bill(longs), "цена": 5 * (tries * bill(shorts) + bill(longs))}
        rows.append([name, f"{num(row['решено'])} ({len(longs)} папок)", num(row["точных"], 1), num(row["цена без надбавки"], 3), num(row["цена"], 3)])
    show("одну голову переспрашивают до первого длинного ответа|решено|точных итогов|цена без надбавки, $|цена, $", rows)
    two = first["голосование, прикидка"]["2"]
    print(f"Группа за те же деньги без надбавки: один раз {num(st.mean(row['y'] for row in found['по папкам']['link'].values()))} за {num(second['без надбавки']['link'], 3)} $, дважды {num(two['решено'])} за {num(2 * second['без надбавки']['link'], 3)} $ (расчёт).\n")

    shares = (0.25, 0.35, first["несовпавших папок"])
    out["мощность"] = {f"{count} папок, {num(gain, 2, True)}": [passes(count, gain, share)[0] for share in shares if gain < share] for count, gain in ((76, 0.15), (76, 0.25), (80, 0.15), (80, 0.25), (80, 0.36), (76, 0.5))}
    show("папок и настоящий выигрыш|видно, случаев из ста, если исходы ветвей различаются в 25, 35 и 53 папках из ста", [[name, ", ".join(num(100 * one, 0) for one in row)] for name, row in out["мощность"].items()])
    costs = {arm: [row["цена"] / 2 for row in found["по папкам"][arm].values()] for arm in ("one", "link")}
    out["денег не хватит"] = {}
    for count in (80, 83):
        over = [sum(chance.choices(costs["one"], k=count)) + sum(chance.choices(costs["link"], k=4 * count)) for _ in range(20_000)]
        out["денег не хватит"][str(count)] = {"в среднем": st.mean(over), "случаев": sum(one > LEFT for one in over) / len(over)}
    print(f"Осталось {num(LEFT)} $. Одна голова против четырёх прогонов группы: " + "; ".join(f"{count} папок — в среднем {num(row['в среднем'])} $, не хватит в {num(100 * row['случаев'], 0)} случаях из ста" for count, row in out["денег не хватит"].items()) + ".")

    rate = {name: st.mean(one["y"] for one in found["по папкам"][arm].values()) for name, arm in (("группа", "link"), ("одна голова", "one"))}
    solved = sum(one["y"] for one in probe["turn"].values())
    bill = [one["цена"] / 2 for one in probe["turn"].values()]
    totals = sorted(sum(chance.choices(bill, k=76)) for _ in range(20_000))
    out["по очереди"] = {"в пробе решено": solved, "папок пробы": len(probe["turn"]), "точных в пробе": st.mean(one["exact"] for one in probe["turn"].values()), "деньги": st.mean(totals), "деньги, 99 из ста": totals[int(0.99 * len(totals))], "видно": {}, "прогноз": {}}
    grid = [step / 100 for step in range(1, 100)]
    weight = [comb(len(probe["turn"]), solved) * one ** solved * (1 - one) ** (len(probe["turn"]) - solved) for one in grid]
    for rival, other in rate.items():
        out["по очереди"]["видно"][rival] = {str(one): seen(76, one * (1 - other), (1 - one) * other) for one in (0.66, 0.75, 0.81, 0.9)}
        out["по очереди"]["прогноз"][rival] = sum(part * seen(76, one * (1 - other), (1 - one) * other) for part, one in zip(weight, grid)) / sum(weight)
    plan = out["по очереди"]
    plan["совпадений ждать"] = {name: plan["точных в пробе"] / 6 * sum(one["exact"] for one in found["по папкам"][arm].values()) for name, arm in (("с группой", "link"), ("с одной головой", "one"))}
    short = {}
    for place, _ in PLACES.values():                                     # папки короче: сколько задач решила одна голова
        for key, one in A.load(str(old.OLD / place))[0].items():
            seed, fill, arm, _ = key.split("|")
            if arm == "one:high" and int(fill) < 44:
                folder = W.make(int(seed), fill=int(fill), **WORLD)
                row = short.setdefault(place, [0, 0])
                row[0] += A.judge(folder, P.parse_answer(one["result"], folder["sites"]))["y"]
                row[1] += 1
    out["папки короче: решила одна голова"] = short
    print("\nПапки короче, решила одна голова: " + "; ".join(f"{place} {good} из {many}" for place, (good, many) in short.items()) + ". Совпадений по очереди ждать: " + ", ".join(f"{name} {num(many, 0)}" for name, many in plan["совпадений ждать"].items()) + ".")
    print(f"\nЧтение по очереди на тех же 76 папках: {num(plan['деньги'])} $, в 99 случаях из ста не больше {num(plan['деньги, 99 из ста'])}. Проверка пар, уровень 0,025:")
    show("решает по очереди|лучше одной головы, видно|лучше группы, видно", [[num(float(one)), *(num(100 * plan["видно"][rival][one], 0) for rival in ("одна голова", "группа"))] for one in plan["видно"]["группа"]])
    print("Прогноз по пробе: лучше одной головы — " + num(plan["прогноз"]["одна голова"]) + ", лучше группы — " + num(plan["прогноз"]["группа"]) + ".")
    Path(sys.argv[4]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
