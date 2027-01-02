"""СЛОН-01R: четвёртый разбор после итогов — по третьему чтению отчёта. Вердикта не меняет, в реестр вердиктом не идёт.

  turn_posthoc4.py ИТОГ.json КУДА.json

Что стоит покупать дальше, одной мерой для всех вариантов.
1. Первая проба и те же десять папок в прошлом опыте: там справка Claude Code была, в пробе её не было.
2. Чтение по очереди на тех же 76 папках. Ответы группы и одной головы куплены, поэтому считаются данными, случаен только новый ответ; исход
   чтения по очереди от них не зависит. Две проверки пар, каждая на уровне 0,025. Исходы — при разной доле решённых на деле.
3. Цена: со справкой группа пишет больше, чем без неё; во столько же раз больше пусть пишет и чтение по очереди. Обмен записками на длинной папке —
   от двух полных кругов до того же удорожания, что на короткой папке прошлого опыта.
4. Два судьи ответа группы на одних и тех же папках: второе чтение той же группой или чтение другим способом. Судья подтверждает число, если второй счёт
   назвал такое же, не ноль. Мера — на сколько ошибка Брайера меньше, чем у одного числа; доли верных берутся с остальных папок.
   Плюс-минус — 1,96 ошибки среднего по папкам.
5. Увидит ли отдельный прогон, что повтор ошибается вместе с собой чаще, чем другое чтение.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from math import comb
from pathlib import Path

import old
import elephant_analyze as A
from turn_analyze import load, table
from turn_posthoc import case, fisher, numbers
from turn_posthoc3 import ALONE, GROUP, TURN, least
from turn_tables import num, show

LEVEL, MARGIN = 0.025, 0.15


def chances(many: int, rate: float) -> list[float]:
    return [comb(many, k) * rate ** k * (1 - rate) ** (many - k) for k in range(many + 1)]


def wins(more: int, less: int) -> bool:
    return more >= least(more + less, LEVEL)


def outcomes(cells: dict, rate: float) -> dict:
    """cells — сколько папок решили (одна голова, группа). Чем кончатся обе проверки, если по очереди решается доля rate."""
    out = dict.fromkeys(("лучше обеих", "лучше одной, от группы не отличить", "не лучше одной", "лучше группы", "группа лучше", "край выше −0,15"), 0.0)
    both, alone, group, none = (chances(cells[one], rate) for one in ((1, 1), (1, 0), (0, 1), (0, 0)))
    count = sum(cells.values())
    for a, pa in enumerate(both):
        for b, pb in enumerate(alone):
            for c, pc in enumerate(group):
                for d, pd in enumerate(none):
                    part = pa * pb * pc * pd
                    first = wins(c + d, cells[1, 1] - a + cells[1, 0] - b)
                    up, down = b + d, cells[1, 1] - a + cells[0, 1] - c
                    second, gain = wins(up, down), (up - down) / count
                    out["лучше обеих"] += part * (first and second)
                    out["лучше одной, от группы не отличить"] += part * (first and not second)
                    out["не лучше одной"] += part * (not first)
                    out["лучше группы"] += part * second
                    out["группа лучше"] += part * wins(down, up)
                    out["край выше −0,15"] += part * (gain - 1.96 * (((up + down) / count - gain ** 2) / count) ** 0.5 > -MARGIN)
    return out


def enough(rival: int, count: int) -> int:
    """Сколько папок надо решить, чтобы обойти соперника хотя бы в половине случаев. Какие именно папки решены — случайно."""
    for solved in range(count + 1):
        ways = {both: comb(rival, both) * comb(count - rival, solved - both) for both in range(max(0, solved - count + rival), min(rival, solved) + 1)}
        if sum(many for both, many in ways.items() if wins(solved - both, rival - both)) * 2 >= comb(count, solved):
            return solved
    return count + 1


def judge(target: dict, second: dict, seeds: list[int]) -> tuple[dict, dict]:
    told = [(seed, target[seed][site] == truth, target[seed][site] != 0 and target[seed][site] == second[seed].get(site))
            for seed in seeds for site, truth in case(seed, 44)["truth"].items() if target[seed].get(site) is not None]
    gains = {}
    for seed in seeds:
        rest = [one for one in told if one[0] != seed]
        share = lambda some: (sum(right for _, right, _ in some) + 0.5) / (len(some) + 1)
        plain, by = share(rest), {same: share([one for one in rest if one[2] == same]) for same in (True, False)}
        gains[seed] = st.mean((plain - right) ** 2 - (by[same] - right) ** 2 for one, right, same in told if one == seed)
    agreed = [right for _, right, same in told if same]
    return gains, {"папок": len(seeds), "чисел": len(told), "верно без судьи": sum(right for _, right, _ in told), "подтверждено": len(agreed), "из них верны": sum(agreed), "выигрыш": st.mean(gains.values()), "±": half(gains.values())}


def half(values) -> float:
    values = list(values)
    return 1.96 * st.stdev(values) / len(values) ** 0.5


def main() -> None:
    parts, out = json.loads(Path(sys.argv[1]).read_text())["по папкам"], {}
    now, bare, stand = (load([old.REPO / "gha_out" / f"elephant01r_{name}"])[0] for name in ("main", "pilot", "stand"))
    early, test = (A.load(str(old.OLD / place))[0] for place in ("pilot", "test"))
    probe = table({arm: "1011-1020" for arm in ("turn", "one", "parts", "link")}, bare)[0]
    was = table({arm: "1011-1020" for arm in ("one", "link")}, early, share=1.0)[0]
    names = {"turn": "по очереди", "one": "одна голова", "parts": "одна голова, папка разложена", "link": "группа"}
    out["первая проба"] = {names[arm]: {"решено": sum(one["y"] for one in rows.values()), "точных": st.mean(one["exact"] for one in rows.values())} for arm, rows in probe.items()}
    out["те же папки, прошлый опыт, со справкой"] = {names[arm]: {"решено": sum(one["y"] for one in rows.values()), "точных": st.mean(one["exact"] for one in rows.values())} for arm, rows in was.items()}
    show("десять папок первой пробы|решено|точных итогов", [[f"{where}: {name}", str(int(row["решено"])), num(row["точных"], 1)] for where in ("первая проба", "те же папки, прошлый опыт, со справкой") for name, row in out[where].items()])

    cells = {(a, b): sum(parts["one"][seed]["y"] == a and parts["link"][seed]["y"] == b for seed in parts["one"]) for a in (0, 1) for b in (0, 1)}
    assert sum(cells.values()) == 76
    out["по очереди: исходы"] = {str(rate): outcomes(cells, rate) for rate in (0.66, 0.75, 0.81, 0.9)}
    for row in out["по очереди: исходы"].values():
        row["лучше одной"] = 1 - row["не лучше одной"]
        assert abs(row["лучше обеих"] + row["лучше одной, от группы не отличить"] + row["не лучше одной"] - 1) < 1e-9
    columns = list(out["по очереди: исходы"]["0.66"])
    show("по очереди решает на деле|" + "|".join(columns), [[num(float(rate)), *(num(100 * row[name], 0) for name in columns)] for rate, row in out["по очереди: исходы"].items()])
    out["сколько папок надо решить"] = {name: enough(sum(row["y"] for row in parts[arm].values()), 76) for name, arm in (("обойти одну голову", "one"), ("обойти группу", "link"))}
    print("Чтобы пройти проверку хотя бы в половине случаев, надо решить папок: " + "; ".join(f"{name} — {many}" for name, many in out["сколько папок надо решить"].items()) + ".\n")

    mean = lambda rows, what: st.mean(row[what] for row in rows.values())
    longer = mean(parts["link"], "выход") / mean(probe["link"], "выход")
    turn = (mean(probe["turn"], "вход") * 0.05 + mean(probe["turn"], "выход") * longer * 0.25) / 1e6
    group = mean(parts["link"], "цена") / 2
    swap = dearer(test)
    out["цена"] = {"со справкой группа пишет больше, раз": longer, "по очереди, папка": turn, "по очереди, 76 папок": 76 * turn, "по очереди, 10 папок": 10 * turn, "группа ещё раз, 76 папок": 76 * group,
                   "все три вместе": 86 * turn + 76 * group, "обмен дороже группы без обмена, раз": swap, "обмен, 86 папок, от": 86 * 2 * group, "обмен, 86 папок, до": 86 * swap * group}
    print("Цена, $: " + "; ".join(f"{name} {num(value)}" for name, value in out["цена"].items()) + ".\n")

    archive, ten, more = numbers(early | test, GROUP), list(range(1011, 1021)), list(range(2001, 2011))
    again = {seed: numbers(bare, GROUP)[seed] for seed in ten} | {seed: numbers(stand, GROUP)[seed] for seed in more}
    sets = {"повтор группы и одна голова, 20 папок": (archive, {"повтор группы": again, "одна голова": numbers(early | test, ALONE)}, ten + more),
            "повтор группы и чтение по очереди, 10 папок": (archive, {"повтор группы": again, "по очереди": numbers(bare, TURN)}, ten)}
    out["судьи ответа группы"], rows = {}, []
    for name, (target, seconds, seeds) in sets.items():
        found = {who: judge(target, second, seeds) for who, second in seconds.items()}
        (one, _), (two, _) = found.values()
        apart = [two[seed] - one[seed] for seed in seeds]
        out["судьи ответа группы"][name] = {who: row for who, (_, row) in found.items()} | {"второй минус первый": {"выигрыш": st.mean(apart), "±": half(apart), "± на 76 папках": half(apart) * (len(seeds) / 76) ** 0.5}}
        rows += [[f"{name}: {who}", f"{row['подтверждено']} из {row['чисел']}", str(row["из них верны"]), f"{num(row['выигрыш'], 3, True)} ± {num(row['±'], 3)}"] for who, (_, row) in found.items()]
        row = out["судьи ответа группы"][name]["второй минус первый"]
        rows.append([f"{name}: второй минус первый", "", "", f"{num(row['выигрыш'], 3, True)} ± {num(row['±'], 3)}"])
    wide = judge(numbers(now, GROUP) | archive, numbers(now, ALONE) | numbers(early | test, ALONE), [seed for seed in sorted({*numbers(now, GROUP), *archive}) if seed in {**numbers(now, ALONE), **numbers(early | test, ALONE)}])[1]
    out["судьи ответа группы"]["одна голова, все папки"] = wide
    rows.append(["одна голова, все папки", f"{wide['подтверждено']} из {wide['чисел']}", str(wide["из них верны"]), f"{num(wide['выигрыш'], 3, True)} ± {num(wide['±'], 3)}"])
    show("судья ответа группы|подтвердил чисел|из них верны|ошибка Брайера меньше, чем у одного числа, на", rows)

    out["повтор ошибается вместе с собой чаще: видно"] = {}
    for rate in (0.1, 0.05):
        first, second = chances(70, rate), chances(125, 1 / 255)
        out["повтор ошибается вместе с собой чаще: видно"][str(rate)] = {str(level): sum(pa * pb for a, pa in enumerate(first) for b, pb in enumerate(second) if pa * pb > 1e-12 and a * 125 > b * 70 and fisher(a, 70, b, 125) < level) for level in (0.05, LEVEL)}
    print("\nВидно, что повтор ошибается вместе с собой чаще, чем другое чтение (70 общих ошибок против 125, у другого чтения 1 на 255): " + "; ".join(
        f"если у повтора {num(100 * float(rate), 0)} из ста — " + ", ".join(f"{num(100 * value, 0)} из ста на уровне {num(float(level), 3)}" for level, value in row.items()) for rate, row in out["повтор ошибается вместе с собой чаще: видно"].items()) + ".")
    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1))


def dearer(rows: dict) -> float:
    """Во сколько раз группа с обменом записками дороже той же группы без обмена: короткая папка прошлого опыта, 60 задач. Первый круг у них общий."""
    bill = {arm: sum(rows[f"{seed}|1|{name}|{role}"]["cost"] for seed in range(2001, 2061) for name, role in A.members(f"{arm}:medium")) for arm in ("order", "talk")}
    return bill["talk"] / bill["order"]


if __name__ == "__main__":
    main()
