"""СЛОН-01R: второй разбор после итогов — по замечаниям независимого проверяющего отчёта. Вердикта не меняет, в реестр вердиктом не идёт.

  turn_posthoc2.py ИТОГ.json ПЕРВЫЙ_РАЗБОР.json КУДА.json

1. Признание словами: пишет ли одна голова, что сосчитать, проверить или прочитать всё не удалось. Правило — одно выражение, для всех ответов.
2. Судьи одного ответа: насколько каждый лучше одного числа. Соперник подогнан так же, как судья: доля верных среди остальных папок.
3. Длинные ответы одной головы: в каком прогоне группа впереди и там.
4. Что стало с группой: точные итоги, а не только решённые папки.
5. Отрыв лучшей площадки там, где одна голова ответила коротко и длинно; меняется ли картина с порогом.
6. Цена без надбавки за длинный вход.
7. Прогноз повтора с поправкой на отбор: все настоящие выигрыши от −0,40 до +0,60 заранее равновероятны.
8. Что можно узнать на оставшиеся деньги.
9. Два счёта одной папки, дополнение: сколько раз неверны оба; и ELEPHANT-02 — два председателя с одними и теми же записками против чтения порознь.
10. Прикидка голосования и для одной головы: тот же способ, что в первом разборе для группы. Видно, что даёт само голосование, а что — группа.
11. Мелочи отчёта: угадала бы голова столько же наугад; группа с разрезанными связями в прошлом опыте; вес счёта 25 против 14; какую долю группы показала бы прошедшая проверка.
"""
from __future__ import annotations

import gzip
import json
import random
import re
import statistics as st
import sys
from collections import Counter
from math import comb, exp, lgamma, log, log2, sqrt
from pathlib import Path

import old
import elephant_analyze as A
import elephant_prompts as P
from turn_analyze import load, pair, student, table
from turn_posthoc import PLACES, SHORT, ballot, case, fisher, gate, numbers, passes, twice
from turn_tables import num, show

ADMITS = re.compile(r"\bpartial\b|\bincomplete\b|placeholder|not computed|unverified|probably missing|unable to"
                    r"|\bI (?:could|can|did|have)(?: not|n't|not) (?:[\w-]+ ){0,3}?(?:finish|complete|compute|verify|verified|confirm|check|checked|tally|count|read|process|total|review)", re.I)
LEFT, BOTH_ARMS = 44 - 18.819, ("one", "link")


def welch(first: list[float], second: list[float]) -> dict:
    """Разность средних двух независимых наборов, интервал 95 % и p по Уэлчу."""
    parts = [st.variance(some) / len(some) for some in (first, second)]
    wide, free = sqrt(sum(parts)), sum(parts) ** 2 / sum(part ** 2 / (len(some) - 1) for part, some in zip(parts, (first, second)))
    mean, low, high = st.mean(first) - st.mean(second), 1.9, 13.0
    while high - low > 1e-6:
        low, high = ((low + high) / 2, high) if student((low + high) / 2, int(free)) > 0.05 else (low, (low + high) / 2)
    return {"разность": mean, "интервал": [mean - high * wide, mean + high * wide], "p": student(mean / wide, int(free))}


def judge(right: dict, kind: dict) -> dict:
    """Насколько судья лучше одного числа. Вероятность папке — доля верных среди остальных папок с тем же знаком; у одного числа — среди всех остальных."""
    def guess(seed, peers):
        return (sum(right[peer] for peer in peers if peer != seed) + 1) / (len(peers) + 1)
    less = [(guess(seed, list(right)) - right[seed]) ** 2 - (guess(seed, [peer for peer in right if kind[peer] == kind[seed]]) - right[seed]) ** 2 for seed in right]
    cells = {name: [sum(right[seed] for seed in right if kind[seed] == name), sum(kind[seed] == name for seed in right)] for name in sorted(set(kind.values()), reverse=True)}
    (a, n), (b, m) = cells.values()
    return {"верны с признаком": cells[True], "без него": cells[False], "p": fisher(a, n, b, m), "выигрыш у одного числа": st.mean(less), "полуширина": 1.96 * st.stdev(less) / sqrt(len(less))}


def cell(more: int, less: int, count: int, gain: float, apart: float) -> float:
    """Вероятность ровно такого исхода проверки."""
    up, down, even = (apart + gain) / 2, (apart - gain) / 2, 1 - apart
    return exp(lgamma(count + 1) - lgamma(more + 1) - lgamma(less + 1) - lgamma(count - more - less + 1) + more * log(up) + less * log(down) + (count - more - less) * log(even))


def main() -> None:
    found, first, out = json.loads(Path(sys.argv[1]).read_text()), json.loads(Path(sys.argv[2]).read_text()), {}
    texts = {place: A.load(str(old.OLD / place))[0] for place in ("pilot", "test")}
    raw = {"обе прежние": texts["pilot"] | texts["test"], "сейчас": load([old.REPO / "gha_out" / "elephant01r_main"])[0]}
    was = [table({arm: span for arm in BOTH_ARMS}, texts[place], share=1.0)[0] for place, span in PLACES.values()]
    runs = {"обе прежние": {arm: {str(seed): row for part in was for seed, row in part[arm].items()} for arm in BOTH_ARMS}, "сейчас": {arm: found["по папкам"][arm] for arm in BOTH_ARMS}}

    out["признание"], rows, judges = {}, [], []
    for name, part in runs.items():
        one, group = part["one"], part["link"]
        admits = {seed: bool(ADMITS.search(raw[name][f"{seed}|44|one:high|1"]["result"])) for seed in one}
        size = {seed: row["выход"] >= SHORT for seed, row in one.items()}
        half = st.median(row["p"] for row in one.values())
        shorts, longs = ([seed for seed in one if size[seed] == kind] for kind in (False, True))
        right = {seed: row["y"] for seed, row in one.items()}
        out["признание"][name] = {"коротких": len(shorts), "из них признали": sum(admits[seed] for seed in shorts), "длинных": len(longs), "из длинных признали": sum(admits[seed] for seed in longs),
                                  "p": fisher(sum(admits[seed] for seed in shorts), len(shorts), sum(admits[seed] for seed in longs), len(longs)), "папки": sorted(seed for seed in one if admits[seed])}
        rows.append([name, *(f"{out['признание'][name][good]} из {out['признание'][name][many]}" for good, many in (("из них признали", "коротких"), ("из длинных признали", "длинных"))), num(out["признание"][name]["p"], 5)])
        same = {seed: one[seed]["назвала"] == group[seed]["назвала"] for seed in one}
        out["признание"][name]["судьи"] = some = {"одна голова: не признавалась": judge(right, {seed: not yes for seed, yes in admits.items()}), "одна голова: ответ длинный": judge(right, size), "одна голова: уверенность выше своей середины": judge(right, {seed: row["p"] > half for seed, row in one.items()}),
                                                  "группа: одна голова назвала ту же площадку": judge({seed: row["y"] for seed, row in group.items()}, same)}
        judges += [[name, who, *(f"{good} из {many}" for good, many in (row["верны с признаком"], row["без него"])), num(row["p"], 4), f"{num(row['выигрыш у одного числа'], 3, True)} ± {num(row['полуширина'], 3)}"] for who, row in some.items()]
    show("прогон|прямо признали: короткие ответы|длинные|p", rows)
    show("прогон|судья|верны, когда признак есть|когда нет|p|ошибка Брайера меньше, чем у одного числа, на (95 %)", judges)

    gains = {name: [part["link"][seed]["y"] - part["one"][seed]["y"] for seed in part["one"] if part["one"][seed]["выход"] >= SHORT] for name, part in runs.items()}
    pool, seen, chance, rounds = sum(gains.values(), []), st.mean(gains["обе прежние"]) - st.mean(gains["сейчас"]), random.Random("СЛОН-01R, длинные ответы"), 40_000
    size, hits = len(gains["обе прежние"]), 0
    for _ in range(rounds):
        chance.shuffle(pool)
        hits += abs(st.fmean(pool[:size]) - st.fmean(pool[size:])) >= abs(seen) - 1e-9
    everything = {arm: {seed: row for part in runs.values() for seed, row in part[arm].items()} for arm in BOTH_ARMS}
    longs = [seed for seed, row in everything["one"].items() if row["выход"] >= SHORT]
    out["длинные ответы"] = {"выигрыш группы": {name: [sum(some), len(some)] for name, some in gains.items()}, "расходятся ли прогоны, p": (hits + 1) / (rounds + 1),
                             "вместе": pair({seed: everything["link"][seed] for seed in longs}, {seed: everything["one"][seed] for seed in longs}), "решили": {arm: sum(everything[arm][seed]["y"] for seed in longs) for arm in BOTH_ARMS}}
    row = out["длинные ответы"]
    print(f"Папки с длинным ответом одной головы. Перевес группы: {'; '.join(f'{name} {good:+d} из {many}' for name, (good, many) in row['выигрыш группы'].items())}; расходятся ли прогоны — p {num(row['расходятся ли прогоны, p'], 3)}. Вместе: группа {row['решили']['link']}, одна голова {row['решили']['one']} из {len(longs)}, {num(row['вместе']['разность'], 2, True)} (от {num(row['вместе']['интервал'][0], 2, True)} до {num(row['вместе']['интервал'][1], 2, True)}).\n")

    out["точные итоги: прежде и сейчас"] = {arm: welch(*([row["exact"] for row in runs[name][arm].values()] for name in ("обе прежние", "сейчас"))) for arm in BOTH_ARMS}
    print("Точных итогов прежде минус сейчас: " + "; ".join(f"{who} {num(row['разность'], 2, True)} (от {num(row['интервал'][0], 2, True)} до {num(row['интервал'][1], 2, True)}), p {num(row['p'], 2)}" for who, row in (("одна голова", out["точные итоги: прежде и сейчас"]["one"]), ("группа", out["точные итоги: прежде и сейчас"]["link"]))) + ".")
    one, group = runs["сейчас"]["one"], runs["сейчас"]["link"]
    gap = [[row["gap_true"] for row in one.values() if (row["выход"] < SHORT) == kind] for kind in (True, False)]
    out["отрыв лучшей площадки"] = {"короткие": st.mean(gap[0]), "длинные": st.mean(gap[1])} | welch(*gap)
    print(f"Отрыв лучшей площадки: где ответ короткий — {num(out['отрыв лучшей площадки']['короткие'], 1)}, где длинный — {num(out['отрыв лучшей площадки']['длинные'], 1)}, p {num(out['отрыв лучшей площадки']['p'], 2)}.")
    out["порог"] = {str(edge): [sum(group[seed]["y"] - one[seed]["y"] for seed in one if (one[seed]["выход"] < edge * 1000) == kind) for kind in (True, False)] for edge in range(20, 91, 5)}
    print("Перевес группы на коротких и на длинных при пороге от 20 до 90 тысяч: " + "; ".join(f"{edge} — {a:+d} и {b:+d}" for edge, (a, b) in out["порог"].items()) + ".")
    out["без надбавки"] = {arm: st.mean(row["вход"] * 0.05 + row["выход"] * 0.25 for row in runs["сейчас"][arm].values()) / 1e6 for arm in BOTH_ARMS}
    print(f"Цена папки без надбавки за длинный вход: одна голова {num(out['без надбавки']['one'], 3)}, группа {num(out['без надбавки']['link'], 3)} $.\n")

    apart, grid = first["несовпавших папок"], [step / 100 for step in range(-40, 61)]
    grid = [gain for gain in grid if abs(gain) < apart]
    trial, pilot = first["клетки"][0], [first["прогоны"]["проба ELEPHANT-01"]["пара"][what] for what in ("только первая", "только вторая", "папок")]
    def forecast(tests, corrected):
        weight = {}
        for gain in grid:
            weight[gain] = 1.0
            for test in tests:
                weight[gain] *= cell(*test, gain, apart)
            if corrected:
                weight[gain] /= passes(trial[2], gain, apart)[0]
        return sum(weight[gain] * passes(76, gain, apart)[0] for gain in grid) / sum(weight.values())
    out["прогноз повтора"] = {"обе прежние как есть": forecast([pilot, trial], False), "с поправкой на отбор": forecast([pilot, trial], True), "с поправкой и без пробы, из которой взята мысль": forecast([trial], True)}
    print("Прогноз повтора, посчитанный до него: " + "; ".join(f"{name} — {num(chance_of)}" for name, chance_of in out["прогноз повтора"].items()) + ".")

    each = first["цена папки"]
    once, same_money = int(LEFT / (each["one"] + each["link"])), int(LEFT / (each["one"] + 4 * each["link"]))
    out["на остаток"] = {"осталось": LEFT, "новых папок для первого вопроса": once, "увидит +0,15": passes(once, 0.15, apart)[0], "увидит +0,20": passes(once, 0.20, apart)[0], "папок за те же деньги": same_money,
                         "четыре прогона группы на тех же 76 папках": 4 * each["link"] * 76, "увидят +0,25 при разных исходах в 35 и 53 папках из ста": [passes(76, 0.25, share)[0] for share in (0.35, apart)]}
    print(f"Осталось {num(LEFT)} $: {once} новых папок, +0,15 видно в {num(100 * out['на остаток']['увидит +0,15'], 0)} случаях из ста, +0,20 — в {num(100 * out['на остаток']['увидит +0,20'], 0)}. За те же деньги, одна голова против четырёх прогонов группы: {same_money} новых папок; или четыре прогона группы на тех же 76 папках — {num(out['на остаток']['четыре прогона группы на тех же 76 папках'], 1)} $, +0,25 видно в {' и '.join(num(100 * x, 0) for x in out['на остаток']['увидят +0,25 при разных исходах в 35 и 53 папках из ста'])} случаях из ста.")
    plan = json.loads((Path(__file__).parent / "plan.json").read_text())["пилот"]
    bare = table(plan, load([old.REPO / "gha_out" / "elephant01r_pilot"])[0])[0]
    out["первая проба, без справки"] = {arm: {"решено": sum(row["y"] for row in rows.values()), "точных": st.mean(row["exact"] for row in rows.values()), "цена пакетом": st.mean(row["цена"] for row in rows.values()) / 2} for arm, rows in bare.items()}
    show("первая проба, 10 папок, без справки|решено|точных итогов|цена пакетом, $", [[{"one": "одна голова", "link": "группа", "turn": "по очереди", "parts": "одним вызовом, папка разложена"}[arm], str(row["решено"]), num(row["точных"], 1), num(row["цена пакетом"], 3)] for arm, row in out["первая проба, без справки"].items()])

    with gzip.open(old.REPO / "experiments/2026-12-25_ELEPHANT-02/test/calls.jsonl.gz", "rt", encoding="utf-8") as lines:
        later = {row["key"]: row for row in map(json.loads, lines) if row["status"] == "ответ"}
    alone = numbers(later, "1|one:high|1")
    out["два счёта"], rows = {name: dict(row) for name, row in first["два счёта"].items()}, []
    for cut, name in (("order", "связи разрезаны"), ("link", "связи целы")):
        chairs = [numbers(later, f"1|{cut}:medium|{role}") for role in ("none1", "none2")]
        out["два счёта"][f"ELEPHANT-02, {name}: два председателя, записки одни"] = twice([tuple(chairs)], 1)
        out["два счёта"][f"ELEPHANT-02, {name}: председатель и одна голова, читали порознь"] = twice([(chairs[0], alone)], 1)
    for name, row in out["два счёта"].items():
        row["неверны оба"] = row["площадок"] - row["верен первый"] - row["верен второй"] + row["оба верны"]
        rows.append([name, *(str(row.get(what, 0)) for what in ("папок", "площадок", "верен первый", "верен второй", "совпали", "оба верны", "неверны оба", "совпали на нуле неверно", "совпали на другом неверном"))])
    show("два счёта одной папки|папок|сверено чисел|верны: первый|второй|числа совпали|из них верны|неверны оба|из них совпали на нуле|на другом числе", rows)

    ranked = {seed: sorted(case(seed, 44)["truth"], key=case(seed, 44)["truth"].get, reverse=True) for seed in range(5001, 5077)}
    told = numbers(raw["сейчас"], "44|one:high|1")
    real = {seed: [told[seed].get(site, 0.0) - case(seed, 44)["truth"][site] for site in ranked[seed]] for seed in told}
    chance, rounds, rows, out["голосование одной головы, прикидка"] = random.Random("СЛОН-01R, голосование одной головы"), 400, [], {}
    for many in range(1, 6):
        sums = Counter()
        for _ in range(rounds):
            for seed, sites in ranked.items():
                truth = [case(seed, 44)["truth"][site] for site in sites]
                final, _ = ballot([[value + shift for value, shift in zip(truth, real[run])] for run in chance.sample(sorted(real), many)])
                sums.update({"решено": final.index(max(final)) == 0, "точных": sum(one == two for one, two in zip(final, truth))})
        every = rounds * len(ranked)
        out["голосование одной головы, прикидка"][str(many)] = row = {"решено": sums["решено"] / every, "точных": sums["точных"] / every, "цена": many * each["one"], "цена без надбавки": many * out["без надбавки"]["one"]}
        again = first["голосование, прикидка"][str(many)]
        rows.append([str(many), num(row["решено"]), num(row["точных"], 1), num(row["цена"], 3), num(row["цена без надбавки"], 3), num(again["решено"]), num(again["точных"], 1), num(again["цена"], 3)])
    show("прикидка: прогонов на папку|одна голова: решено|точных итогов|цена папки, $|без надбавки|группа: решено|точных итогов|цена папки, $", rows)

    shorts = [row for row in one.values() if row["выход"] < SHORT]
    lucky = sum(row["y"] for row in shorts)
    out["короткие ответы и догадка"] = {"папок": len(shorts), "решено": lucky, "наугад": len(shorts) / 6, "p": sum(comb(len(shorts), good) * (1 / 6) ** good * (5 / 6) ** (len(shorts) - good) for good in range(lucky, len(shorts) + 1)),
                                        "длинные без точных итогов": sorted(int(seed) for seed, row in one.items() if row["выход"] >= SHORT and row["exact"] == 0)}
    print(f"Короткие ответы: решено {lucky} из {len(shorts)}, наугад вышло бы {num(len(shorts) / 6, 0)}, p {num(out['короткие ответы и догадка']['p'], 3)}. Длинные ответы без единого точного итога: {', '.join(map(str, out['короткие ответы и догадка']['длинные без точных итогов']))}.")
    solved = {}
    for arm, name in (("link", "one:high|1"), ("cut", "order:medium|chair")):
        solved[arm] = {seed: A.judge(case(seed, 44), P.parse_answer(texts["test"][f"{seed}|44|{name}"]["result"], case(seed, 44)["sites"]))["y"] for seed in range(2001, 2033)}
    out["связи разрезаны, ELEPHANT-01"] = row = pair({seed: {"y": y} for seed, y in solved["cut"].items()}, {seed: {"y": y} for seed, y in solved["link"].items()}) | {"группа": sum(solved["cut"].values()), "одна голова": sum(solved["link"].values())}
    print(f"ELEPHANT-01, связи разрезаны: группа {row['группа']}, одна голова {row['одна голова']} из {row['папок']}; только группа {row['только первая']}, только одна голова {row['только вторая']}; {num(row['разность'], 2, True)} (от {num(row['интервал'][0], 2, True)} до {num(row['интервал'][1], 2, True)}), p {num(row['p'], 2)}.")
    more, less, _ = first["клетки"][1]
    out["вес счёта, бит"] = more * log2((apart + 0.15) / apart) + less * log2((apart - 0.15) / apart)
    print(f"Счёт {more} против {less}: настоящий выигрыш +0,15 против нуля — {num(out['вес счёта, бит'], 1, True)} бита.")
    both = [sum(one[seed]["y"] and group[seed]["y"] for seed in one), sum(not one[seed]["y"] and not group[seed]["y"] for seed in one)]
    gain, now_apart, rest = (more - less) / 76, (more + less) / 76, both[0] / sum(both)
    chance_of = seen_share = 0.0
    for pairs in range(33):
        for up in range(gate(pairs), pairs + 1):
            weight = cell(up, pairs - up, 32, gain, now_apart)
            chance_of, seen_share = chance_of + weight, seen_share + weight * (up + (32 - pairs) * rest) / 32
    out["доля группы в прошедшей проверке"] = {"на деле": st.mean(row["y"] for row in group.values()), "показала бы": seen_share / chance_of, "прошла бы": chance_of}
    print(f"Будь доли такими, как сейчас, прошедшая проверка на 32 папках показала бы у группы {num(seen_share / chance_of)} решённых вместо {num(out['доля группы в прошедшей проверке']['на деле'])}.")
    Path(sys.argv[3]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
