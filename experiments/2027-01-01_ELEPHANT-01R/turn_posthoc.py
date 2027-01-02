"""СЛОН-01R: разбор после итогов. Придуман, когда числа повтора уже были видны; вердикта не меняет, в реестр из него ничего не идёт.

  turn_posthoc.py ИТОГ.json КУДА.json      печатает таблицы markdown, в КУДА — те же числа целиком

1. Те же две ветви в пробе ELEPHANT-01 (10 папок), в его проверке (32) и сейчас (76): изменилось ли что-то в самих ветвях.
2. Поправка на отбор: повтор ставили только потому, что прежняя проверка прошла, и прошла на грани. Какой настоящий выигрыш лучше всего объясняет
   обе проверки вместе, если это учесть. Папка — одно из трёх: решила только группа, только одна голова, поровну.
3. Почему большой перевес в счёте даёт малый перевес в выборе: доля решённых при 0, 1 … 6 верных итогах.
4. Второе чтение как судья группы: архив и сейчас, тем же счётом.
5. Сколько папок нужно, чтобы увидеть такой выигрыш.
6. Одна голова, которая бросила считать (ответ короче 40 тысяч токенов), и она же, когда считала: верна ли, уверена ли, сколько стоит; что на тех же папках
   у группы. Рядом — архив и первая проба, где справки не было. Длина ответа как судья одной головы — тем же счётом, что и судья группы.
7. Когда одна голова бросает считать: те же задачи ELEPHANT-01 в папке вчетверо короче и разные усилия. На низком усилии у десяти задач по четыре ответа.
8. Связка: папку читает одна голова, а если её ответ короткий — группа. Что дала бы на готовых ответах и сколько стоит.
9. Два счёта одной папки: когда оба назвали площадке одно число, верно ли оно. Пары разные: группа и одна голова, группа дважды, одна голова дважды,
   четыре копии на низком усилии. Ноль отдельно: так голова пишет, когда не считала.
10. Прикидка, не опыт: что дало бы голосование нескольких прогонов группы. Отклонения от правды берутся у настоящих прогонов целиком, все шесть разом,
    и переносятся на другие папки: лучшей площадке — отклонение лучшей, второй — второй. Ошибки разных прогонов считаются независимыми; пункт 9 это проверяет.
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from collections import Counter
from functools import cache
from itertools import combinations
from math import comb, exp, lgamma, log
from pathlib import Path

import old
import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W
from turn_analyze import agree, load, mean_test, pair, table
from turn_run import WORLD
from turn_tables import num, show

PLACES = {"проба ELEPHANT-01": ("pilot", "1011-1020"), "проверка ELEPHANT-01": ("test", "2001-2032")}
ALPHA, SHORT = 0.05, 40_000


def fisher(a: int, n: int, b: int, m: int) -> float:
    """Точный двусторонний критерий: a из n против b из m."""
    ways = [comb(n, x) * comb(m, a + b - x) for x in range(max(0, a + b - m), min(n, a + b) + 1)]
    mine = comb(n, a) * comb(m, b)
    return sum(way for way in ways if way <= mine) / comb(n + m, a + b)


@cache
def gate(both: int) -> int:
    """Наименьший перевес «только группы», с которым проверка пар проходит при стольких несовпавших папках; нет такого — больше их числа."""
    return next((more for more in range(both + 1) if 2 * more > both and A.mcnemar(more, both - more) < ALPHA), both + 1)


def passes(count: int, gain: float, apart: float) -> tuple[float, float]:
    """(в какой доле проверок на count папках группа победит, какой перевес тогда выйдет в среднем). apart — доля несовпавших папок."""
    up, down, even = (apart + gain) / 2, (apart - gain) / 2, 1 - apart
    chance = total = 0.0
    for both in range(count + 1):
        for more in range(gate(both), both + 1):
            less = both - more
            if (down == 0 and less) or (even == 0 and both < count):
                continue
            one = exp(lgamma(count + 1) - lgamma(more + 1) - lgamma(less + 1) - lgamma(count - both + 1) + more * log(up) + (less * log(down) if less else 0) + ((count - both) * log(even) if both < count else 0))
            chance, total = chance + one, total + one * (more - less) / count
    return chance, total / chance if chance else 0.0


def likely(tests: list[tuple[int, int, int]], chosen: bool) -> dict:
    """Самый правдоподобный выигрыш и интервал 95 % по отношению правдоподобий. tests — (только группа, только одна голова, папок); chosen — первая проверка известна потому, что прошла."""
    grid = {}
    for step in range(-20, 51):
        gain = step / 100
        best = -1e9
        for share in range(max(abs(step) + 1, 20), 91, 2):
            apart = share / 100
            up, down = (apart + gain) / 2, (apart - gain) / 2
            fit = sum(more * log(up) + less * log(down) + (count - more - less) * log(1 - apart) for more, less, count in tests)
            if chosen:
                fit -= log(max(passes(tests[0][2], gain, apart)[0], 1e-300))
            best = max(best, fit)
        grid[gain] = best
    top = max(grid, key=grid.get)
    inside = [gain for gain, fit in grid.items() if fit > grid[top] - 1.9207]
    return {"выигрыш": top, "интервал": [min(inside), max(inside)]}


@cache
def case(seed: int, fill: int) -> dict:
    return W.make(seed, fill=fill, **WORLD)


def numbers(rows: dict, name: str) -> dict[int, dict]:
    """Итоги, которые назвала ветвь: {зерно: {площадка: число}}. name — «посторонних|ветвь|роль»; негодный ответ пропускается."""
    told = {}
    for key, row in rows.items():
        seed, rest = key.split("|", 1)
        if rest == name:
            answer = P.parse_answer(row["result"], case(int(seed), int(name.split("|")[0]))["sites"])
            if answer:
                told[int(seed)] = answer["totals"]
    return told


def twice(pairs: list[tuple[dict, dict]], fill: int) -> dict:
    """Два счёта одной папки, площадка за площадкой. «Ждали» — сколько раз оба были бы верны, будь ошибки независимы."""
    sums, folders = Counter(), set()
    for first, second in pairs:
        part = Counter()
        for seed in first.keys() & second.keys():
            folders.add(seed)
            for site, truth in case(seed, fill)["truth"].items():
                one, two = first[seed].get(site), second[seed].get(site)
                if one is None or two is None:
                    continue
                part.update({"площадок": 1, "верен первый": one == truth, "верен второй": two == truth, "оба верны": one == two == truth, "совпали": one == two,
                             "совпали на нуле неверно": one == two == 0 != truth, "совпали на другом неверном": one == two != truth and one != 0})
        sums.update(part)
        sums["ждали"] += part["верен первый"] * part["верен второй"] / max(part["площадок"], 1)
    return {"папок": len(folders)} | dict(sums)


def ballot(runs: list[list[float]]) -> tuple[list[float], list[bool]]:
    """Голосование: у площадки берётся ненулевое число, названное хотя бы двумя прогонами (чаще других); нет такого — медиана."""
    final, sure = [], []
    for told in zip(*runs):
        top = Counter(number for number in told if number).most_common(1)
        sure.append(bool(top) and top[0][1] >= 2)
        final.append(top[0][0] if sure[-1] else st.median_low(told))
    return final, sure


def main() -> None:
    found, out = json.loads(Path(sys.argv[1]).read_text()), {}
    runs = {name: {arm: {str(seed): row for seed, row in part.items()} for arm, part in table({"one": span, "link": span}, A.load(str(old.OLD / place))[0], share=1.0)[0].items()} for name, (place, span) in PLACES.items()}
    both = {arm: runs["проба ELEPHANT-01"][arm] | runs["проверка ELEPHANT-01"][arm] for arm in ("one", "link")}
    runs["сейчас"] = {arm: found["по папкам"][arm] for arm in ("one", "link")}

    out["прогоны"] = {name: {"пара": pair(part["link"], part["one"]), "точных итогов": mean_test([part["link"][seed]["exact"] - part["one"][seed]["exact"] for seed in part["one"]]), "отрыв лучшей площадки": st.mean(row["gap_true"] for row in part["one"].values()),
                             **{arm: {"решено": sum(row["y"] for row in rows.values()), "точных": st.mean(row["exact"] for row in rows.values()), "уверенность": st.mean(row["p"] for row in rows.values())} for arm, rows in part.items()}} for name, part in [*runs.items(), ("обе прежние", both)]}
    show("прогон|папок|решила одна голова|решила группа|выигрыш группы|точных итогов: одна голова|группа|разность, 95 %|уверенность: одна голова|группа|отрыв лучшей площадки", [[name, str(row["пара"]["папок"]), f"{row['one']['решено']} ({num(row['one']['решено'] / row['пара']['папок'])})", f"{row['link']['решено']} ({num(row['link']['решено'] / row['пара']['папок'])})",
          num(row["пара"]["разность"], 2, True), num(row["one"]["точных"], 1), num(row["link"]["точных"], 1), f"{num(row['точных итогов']['среднее'], 1, True)} (от {num(row['точных итогов']['интервал'][0], 1, True)} до {num(row['точных итогов']['интервал'][1], 1, True)})", num(row["one"]["уверенность"]), num(row["link"]["уверенность"]), num(row["отрыв лучшей площадки"], 0)] for name, row in out["прогоны"].items()])
    was, now = out["прогоны"]["обе прежние"], out["прогоны"]["сейчас"]
    out["та же ли ветвь"] = {arm: fisher(was[arm]["решено"], was["пара"]["папок"], now[arm]["решено"], now["пара"]["папок"]) for arm in ("one", "link")}
    print("Решено прежде и сейчас, точный критерий: " + "; ".join(f"{name} — p {num(out['та же ли ветвь'][arm], 3)}" for name, arm in (("одна голова", "one"), ("группа", "link"))) + ".\n")

    cells = lambda name: (out["прогоны"][name]["пара"]["только первая"], out["прогоны"][name]["пара"]["только вторая"], out["прогоны"][name]["пара"]["папок"])
    tests = [cells("проверка ELEPHANT-01"), cells("сейчас")]
    apart = sum(more + less for more, less, _ in tests) / sum(count for *_, count in tests)
    out["несовпавших папок"], out["клетки"] = apart, tests
    out["правдоподобие"] = {"только сейчас": likely(tests[1:], False), "обе проверки, без поправки": likely(tests, False), "обе проверки, с поправкой на отбор": likely(tests, True)}
    show("по каким данным|самый правдоподобный выигрыш|95 %", [[name, num(row["выигрыш"], 2, True), f"от {num(row['интервал'][0], 2, True)} до {num(row['интервал'][1], 2, True)}"] for name, row in out["правдоподобие"].items()])
    out["отбор"] = {str(gain): {str(count): passes(count, gain, apart) for count in (32, 76)} for gain in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)}
    show("настоящий выигрыш|прежняя проверка (32 папки) прошла бы, случаев из ста|и показала бы тогда в среднем|повтор (76 папок) прошёл бы", [[num(float(gain), 2, True), num(100 * row["32"][0], 0), num(row["32"][1], 2, True), num(100 * row["76"][0], 0)] for gain, row in out["отбор"].items()])

    out["верных итогов и выбор"] = {name: {arm: [[sum(row["exact"] == many for row in part[arm].values()), sum(row["y"] for row in part[arm].values() if row["exact"] == many)] for many in range(7)] for arm in ("one", "link")} for name, part in (("обе прежние", both), ("сейчас", runs["сейчас"]))}
    show("ветвь|" + "|".join(f"{many} верных" for many in range(7)), [[f"{who}, {name}", *(f"{good} из {many}" for many, good in rows[arm])] for name, rows in out["верных итогов и выбор"].items() for who, arm in (("одна голова", "one"), ("группа", "link"))])

    out["судья"] = {name: agree(part["link"], part["one"]) for name, part in (("обе прежние", both), ("сейчас", runs["сейчас"]))}
    for name, row in out["судья"].items():
        row["p"] = fisher(row["совпали"]["группа верна"], row["совпали"]["папок"], row["разошлись"]["группа верна"], row["разошлись"]["папок"])
    show("прогон|совпали с одной головой: группа верна|разошлись: группа верна|p|Брайер судьи|одного числа|уверенности группы, подогнанной", [[name, *(f"{row[what]['группа верна']} из {row[what]['папок']}" for what in ("совпали", "разошлись")), num(row["p"], 4), *(num(row[f"Брайер {what}"], 3) for what in ("судьи", "одного числа", "подогнанной уверенности группы"))] for name, row in out["судья"].items()])

    each = {arm: st.mean(row["цена"] for row in runs["сейчас"][arm].values()) / 2 for arm in ("one", "link")}
    out["цена папки"], out["сколько папок"] = each, {}
    for gain in (0.15, 0.20):
        out["сколько папок"][str(gain)] = {str(power): next(count for count in range(40, 1000, 2) if passes(count, gain, apart)[0] >= power) for power in (0.8, 0.95)}
    show("настоящий выигрыш|папок, чтобы увидеть в 80 случаях из ста|в 95|цена, $", [[num(float(gain), 2, True), str(row["0.8"]), str(row["0.95"]), f"{num(row['0.8'] * sum(each.values()), 0)} и {num(row['0.95'] * sum(each.values()), 0)}"] for gain, row in out["сколько папок"].items()])

    plan = json.loads((Path(__file__).parent / "plan.json").read_text())["пилот"]
    bare = table(plan, load([old.REPO / "gha_out" / "elephant01r_pilot"])[0])[0]
    out["бросила считать"], rows, judges = {}, [], []
    for name, part in (("обе прежние, со справкой", both), ("первая проба, без справки", bare), ("сейчас, со справкой", runs["сейчас"])):
        one, group, kinds = part["one"], part["link"], {}
        for kind, some in (("бросила", [seed for seed in one if one[seed]["выход"] < SHORT]), ("считала", [seed for seed in one if one[seed]["выход"] >= SHORT])):
            mean = lambda arm, what: st.mean(arm[seed][what] for seed in some)
            kinds[kind] = {"папок": len(some), "решила одна голова": sum(one[seed]["y"] for seed in some), "точных": mean(one, "exact"), "уверенность": mean(one, "p"), "не сосчитала": sum(one[seed]["p"] <= 0.2 for seed in some), "токенов": mean(one, "выход"), "цена пакетом": mean(one, "цена") / 2, "решила группа": sum(group[seed]["y"] for seed in some), "точных у группы": mean(group, "exact")}
            rows.append([name, kind, str(len(some)), f"{kinds[kind]['решила одна голова']} ({num(kinds[kind]['решила одна голова'] / len(some))})", num(kinds[kind]["уверенность"]), str(kinds[kind]["не сосчитала"]), num(kinds[kind]["точных"], 1), num(kinds[kind]["токенов"] / 1000, 0), num(kinds[kind]["цена пакетом"], 3), f"{kinds[kind]['решила группа']} ({num(kinds[kind]['решила группа'] / len(some))})", num(kinds[kind]["точных у группы"], 1)])
        judge = agree(one, {seed: {"назвала": row["назвала"] if row["выход"] >= SHORT else "бросила"} for seed, row in one.items()})       # «совпали» здесь значит «считала»
        judge["p"] = fisher(kinds["бросила"]["решила одна голова"], kinds["бросила"]["папок"], kinds["считала"]["решила одна голова"], kinds["считала"]["папок"])
        out["бросила считать"][name] = kinds | {"судья": judge}
        judges.append([name, num(judge["p"], 4), *(num(judge[f"Брайер {what}"], 3) for what in ("судьи", "одного числа", "подогнанной уверенности группы"))])
    show("прогон|одна голова|папок|решила|её уверенность|из них не выше 0,2|точных итогов|пишет, тыс. токенов|цена пакетом, $|группа на тех же папках решила|точных итогов у группы", rows)
    show("прогон|бросила против считала, p|Брайер судьи по длине|одного числа|уверенности самой головы, подогнанной", judges)

    cells = {}
    for place, _ in PLACES.values():
        for key, row in A.load(str(old.OLD / place))[0].items():
            seed, fill, arm, _ = key.split("|")
            if arm.startswith("one:") and int(fill) > 1:                        # короткая папка считается за десять тысяч токенов: там короткий ответ ничего не значит
                folder = W.make(int(seed), fill=int(fill), **WORLD)
                cells.setdefault((int(fill), arm.split(":")[1]), []).append((row["inp"], row["out"], A.judge(folder, P.parse_answer(row["result"], folder["sites"]))))
    out["длина и усилие"] = [{"раз": fill, "усилие": effort, "вход": st.mean(inp for inp, *_ in rows), "ответов": len(rows), "короче 40 тысяч": sum(size < SHORT for _, size, _ in rows), "решено": sum(one["y"] for *_, one in rows), "точных": st.mean(one["exact"] for *_, one in rows)} for (fill, effort), rows in sorted(cells.items())]
    show("архив: папка, тыс. токенов|усилие одной головы|ответов|ответ короче 40 тысяч|решено|точных итогов", [[num(row["вход"] / 1000, 0), {"low": "низкое", "medium": "среднее", "high": "высокое"}[row["усилие"]], str(row["ответов"]), f"{row['короче 40 тысяч']} ({num(row['короче 40 тысяч'] / row['ответов'])})", f"{row['решено']} ({num(row['решено'] / row['ответов'])})", num(row["точных"], 1)] for row in out["длина и усилие"]])

    out["связка"], rows = {}, []
    everything = {arm: both[arm] | runs["сейчас"][arm] for arm in ("one", "link")}
    for name, part in (("обе прежние", both), ("сейчас", runs["сейчас"]), ("всё вместе", everything)):
        one, group = part["one"], part["link"]
        short = {seed for seed in one if one[seed]["выход"] < SHORT}
        chain = {seed: group[seed] if seed in short else one[seed] for seed in one}
        out["связка"][name] = row = {"папок": len(one), "одна голова": sum(one[seed]["y"] for seed in one), "группа": sum(group[seed]["y"] for seed in one), "связка": sum(chain[seed]["y"] for seed in one), "связка − группа": pair(chain, group),
                                     "цена": {"одна голова": st.mean(one[seed]["цена"] for seed in one) / 2, "группа": st.mean(group[seed]["цена"] for seed in one) / 2, "связка": st.mean(one[seed]["цена"] + (group[seed]["цена"] if seed in short else 0) for seed in one) / 2}}
        rows.append([name, str(len(one)), *(str(row[who]) for who in ("одна голова", "группа", "связка")), *(num(row["цена"][who], 3) for who in ("одна голова", "группа", "связка"))])
    show("связка: короткий ответ — папку читает группа|папок|решила одна голова|группа|связка|цена папки пакетом, $: одна голова|группа|связка", rows)
    archive = A.load(str(old.OLD / "pilot"))[0] | A.load(str(old.OLD / "test"))[0]
    now, bare, stand = (load([old.REPO / "gha_out" / f"elephant01r_{name}"])[0] for name in ("main", "pilot", "stand"))
    group, alone = "link:medium|chair", "one:high|1"
    low = [numbers(archive, f"12|one:low|{copy}") for copy in (1, 2, 3, 4)]
    out["два счёта"] = {
        "длинная папка, сейчас: группа и одна голова": twice([(numbers(now, f"44|{group}"), numbers(now, f"44|{alone}"))], 44),
        "длинная папка, прошлый опыт: группа и одна голова": twice([(numbers(archive, f"44|{group}"), numbers(archive, f"44|{alone}"))], 44),
        "вчетверо короче: группа и одна голова": twice([(numbers(archive, f"12|{group}"), numbers(archive, f"12|{alone}"))], 12),
        "короткая: группа и одна голова": twice([(numbers(archive, f"1|{group}"), numbers(archive, f"1|{alone}"))], 1),
        "длинная: группа дважды": twice([(numbers(archive, f"44|{group}"), numbers(stand, f"44|{group}"))], 44),
        "длинная: группа дважды, второй раз без справки": twice([(numbers(archive, f"44|{group}"), numbers(bare, f"44|{group}"))], 44),
        "длинная: одна голова дважды, второй раз без справки": twice([(numbers(archive, f"44|{alone}"), numbers(bare, f"44|{alone}"))], 44),
        "вчетверо короче: одна голова на низком усилии, четыре копии, шесть пар": twice(list(combinations(low, 2)), 12)}
    show("два счёта одной папки|папок|сверено чисел|верны: первый|второй|верны оба|ждали при независимых ошибках|числа совпали|из них верны|неверны: ноль|другое число", [[name, *(str(row.get(what, 0)) for what in ("папок", "площадок", "верен первый", "верен второй", "оба верны")),
         num(row["ждали"], 1), *(str(row.get(what, 0)) for what in ("совпали", "оба верны", "совпали на нуле неверно", "совпали на другом неверном"))] for name, row in out["два счёта"].items()])
    again = {name: [[sum(told[seed].get(site) == truth for site, truth in case(seed, 44)["truth"].items()) for told in (first, second)] for seed in sorted(first.keys() & second.keys())]
             for name, first, second in (("со справкой", numbers(archive, f"44|{group}"), numbers(stand, f"44|{group}")), ("второй раз без справки", numbers(archive, f"44|{group}"), numbers(bare, f"44|{group}")))}
    out["группа дважды, верных итогов по папкам"] = again
    print("Группа дважды на одной папке, верных итогов из шести: " + "; ".join(f"{name} — " + ", ".join(f"{one} и {two}" for one, two in rows) for name, rows in again.items()) + ".\n")

    ranked = {seed: sorted(case(seed, 44)["truth"], key=case(seed, 44)["truth"].get, reverse=True) for seed in range(5001, 5077)}
    real = {seed: [told.get(site, 0.0) - case(seed, 44)["truth"][site] for site in ranked[seed]] for seed, told in numbers(now, f"44|{group}").items()}
    chance, rounds, rows = random.Random("СЛОН-01R, голосование"), 400, []
    out["голосование, прикидка"] = {}
    for many in range(1, 7):
        sums = Counter()
        for _ in range(rounds):
            for seed, sites in ranked.items():
                truth = [case(seed, 44)["truth"][site] for site in sites]
                final, sure = ballot([[value + shift for value, shift in zip(truth, real[run])] for run in chance.sample(sorted(real), many)])
                sums.update({"решено": final.index(max(final)) == 0, "точных": sum(one == two for one, two in zip(final, truth)), "подтверждено": sum(sure), "подтверждено верно": sum(yes and one == two for yes, one, two in zip(sure, final, truth))})
        every = rounds * len(ranked)
        out["голосование, прикидка"][str(many)] = row = {"решено": sums["решено"] / every, "точных": sums["точных"] / every, "подтверждено": sums["подтверждено"] / every, "из них верны": sums["подтверждено верно"] / sums["подтверждено"] if sums["подтверждено"] else None, "цена": many * each["link"]}
        rows.append([str(many), num(row["решено"]), num(row["точных"], 1), num(row["подтверждено"], 1), num(row["из них верны"], 3) if row["из них верны"] else "—", num(row["цена"], 3)])
    show("прикидка: прогонов группы|решено|точных итогов из шести|чисел, названных дважды|из них верны|цена папки, $", rows)
    print(f"Один прогон группы на деле: {num(st.mean(row['y'] for row in runs['сейчас']['link'].values()))}; одна голова: {num(st.mean(row['y'] for row in runs['сейчас']['one'].values()))} за {num(each['one'], 3)} $.")
    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
