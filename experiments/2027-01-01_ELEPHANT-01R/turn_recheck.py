"""СЛОН-01R: пересчёт итогов вторым кодом. Из анализа сюда не взято ничего: правда читается из текста записок (elephant_check), ответ
разбирается регулярными выражениями (recheck из ELEPHANT-01), проверки и слова вердиктов написаны заново по словам плана.

  turn_recheck.py ЧАСТЬ_ПЛАНА ИТОГ_АНАЛИЗА.json ПАПКА_ОТВЕТОВ …      код 0 — расхождений нет

Заодно каждое поручение собирается заново из зерна и записанных записок, его отпечаток сверяется с журналом вызовов.
Генератор папок, разрез по отделам и тексты поручений общие: проверяется счёт, а не смысл мер.
Сверяется всё, что печатает анализ, кроме второго чтения как судьи и служебных счётчиков (коротких, оборванных, негодных ответов, остановок).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

from scipy.stats import norm
from scipy.stats import t as students

import old  # noqa: F401
import elephant_prompts as P
import elephant_world as W
import recheck as Second
import turn_prompts as T

LEVEL = {"one": "high", "parts": "high", "link": "medium", "turn": "medium"}
CALLS = {"one": ["1"], "parts": ["1"], "link": ["h1", "h2", "h3", "h4", "chair"], "turn": ["p1", "p2", "p3", "p4", "end"]}
for some in ("one", "link", "turn"):                        # те же вызовы без справки Claude Code
    LEVEL[f"bare{some}"], CALLS[f"bare{some}"] = LEVEL[some], CALLS[some]
NOTED = ("one", "link", "turn")                              # эти ветви в проверке идут со справкой
bad: list[str] = []
count = 0


def same(one, other, eps: float) -> bool:
    return one == other or isinstance(one, (int, float)) and isinstance(other, (int, float)) and abs(one - other) <= eps


def need(one, other, what: str, eps: float = 1e-6) -> None:
    global count
    count += 1
    if not same(one, other, eps):
        bad.append(what)
        print(f"РАСХОЖДЕНИЕ: {what}: здесь {one}, в анализе {other}")


def journal(folders: list[Path]) -> tuple[dict, dict]:
    """Первый ответ на каждый вызов и деньги по токенам всех попыток, по обычной цене: 0,1 и 0,5 доллара за миллион, свыше ста тысяч входа — впятеро."""
    rows = []
    for folder in folders:
        for path in sorted(folder.glob("calls.jsonl*")):
            with gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else path.open(encoding="utf-8") as lines:
                rows += [json.loads(line) for line in lines]
    first, money = {}, {}
    for row in sorted(rows, key=lambda row: row["ts"]):
        rate = 5 if (row.get("inp") or 0) > 100_000 else 1
        money[row["key"]] = money.get(row["key"], 0.0) + rate * (0.1 * (row.get("inp") or 0) + 0.5 * (row.get("out") or 0)) / 1e6
        if row["status"] == "ответ":
            first.setdefault(row["key"], row)
    return first, money


def prompt(t: dict, arm: str, role: str, notes: list[str]) -> str:
    arm = arm.replace("bare", "")
    if arm == "one":
        return P.one(t)
    if arm == "parts":
        return T.parts(t)
    if role in ("chair", "end"):
        return (P.chair if arm == "link" else T.end)(t, notes)
    j = int(role[1])
    return P.head(t, "link", j) if arm == "link" else T.turn(t, j, notes[:j - 1])


def pairs(first: list[int], second: list[int]) -> tuple[float, float, float, float]:
    """Разность долей, p точной двусторонней проверки знаков и 95 % Бонетта — Прайса: обычный интервал среднего, когда к разностям добавлены одна +1 и одна −1."""
    up, down = sum(a > b for a, b in zip(first, second)), sum(a < b for a, b in zip(first, second))
    tail = sum(Fraction(math.comb(up + down, i), 2 ** (up + down)) for i in range(min(up, down) + 1))
    more = [a - b for a, b in zip(first, second)] + [1, -1]
    middle = sum(more) / len(more)
    wide = float(norm.ppf(0.975)) * math.sqrt((sum(one * one for one in more) / len(more) - middle ** 2) / len(more))
    return (up - down) / len(first), float(min(Fraction(1), 2 * tail)), max(-1.0, middle - wide), min(1.0, middle + wide)


def span(values: list[float]) -> tuple[float, float, float]:
    """Среднее и его 95 % по Стьюденту."""
    middle = sum(values) / len(values)
    wide = float(students.ppf(0.975, len(values) - 1)) * math.sqrt(sum((one - middle) ** 2 for one in values) / (len(values) - 1) / len(values))
    return middle, middle - wide, middle + wide


def four(two: list[dict], six: list[dict], level: float) -> dict:
    """Четыре проверки по словам плана: {имя: (среднее или разность, p, p по Холму, слово, низ 95 %, верх 95 %, в каких обёртках видна сама по себе)}.
    Папка — {ветвь: (решено, точных итогов, …)}. two — папки с обеими ветвями первой ступени, six — со всеми шестью."""
    solved = lambda rows, arm: [row[arm][0] for row in rows]
    gap, p, low, high = pairs(solved(two, "link"), solved(two, "one"))
    said = {"повтор": (gap, p, p, "не решено" if p >= level else "да" if gap > 0 else "наоборот", low, high, None)}
    if len(six) < 3:
        return said
    raw = {"без справки": pairs(solved(six, "barelink"), solved(six, "bareone"))}
    for name, values in (("справка", [(row["link"][1] - row["one"][1]) - (row["barelink"][1] - row["bareone"][1]) for row in six]),
                         ("цепочка", [((row["turn"][0] - row["link"][0]) + (row["bareturn"][0] - row["barelink"][0])) / 2 for row in six])):
        middle, low, high = span(values)
        error = math.sqrt(sum((one - middle) ** 2 for one in values) / (len(values) - 1) / len(values))
        raw[name] = (middle, 2 * float(students.sf(abs(middle) / error, len(values) - 1)) if error else float(middle == 0), low, high)
    order = sorted(raw, key=lambda name: raw[name][1])
    alone = []                                               # обёртки, где разница видна сама по себе и в ту же сторону, что среднее
    for where, prefix in (("со справкой", ""), ("без справки", "bare")):
        gap, p, *_ = pairs(solved(six, prefix + "turn"), solved(six, prefix + "link"))
        if p < level and (gap > 0) == (raw["цепочка"][0] > 0) and raw["цепочка"][0] != 0:
            alone.append(where)
    for name, (up, down) in {"без справки": ("да", "наоборот"), "справка": ("усиливает", "ослабляет"), "цепочка": ("помогает", "мешает")}.items():
        place = order.index(name)                            # Холм: наибольшее из (3 − i)·p(i) по всем, кто не дальше
        holm = min(1.0, max((3 - i) * raw[order[i]][1] for i in range(place + 1)))
        middle, p, low, high = raw[name]
        said[name] = (middle, p, holm, "не решено" if holm >= level else up if middle > 0 else down, low, high, alone if name == "цепочка" else None)
    return said


def beside(mine: dict, other: tuple, passed: bool) -> list[tuple]:
    """Строка проверки у первого кода рядом со вторым: [(что, у второго, у первого)]."""
    gap, p, holm, word, low, high, alone = other
    return [("разность", gap, mine.get("разность", mine.get("среднее"))), ("p", p, mine["p"]), ("p по Холму", holm, mine.get("p по Холму", mine["p"])), ("низ 95 %", low, mine["интервал"][0]), ("верх 95 %", high, mine["интервал"][1]),
            ("итог", word, mine["итог"]), ("вердикт или описание", passed, mine["вердикт"]), ("видна сама по себе", alone, mine.get("видна отдельно"))]


def main() -> None:
    part, place, folders = sys.argv[1], Path(sys.argv[2]), [Path(word) for word in sys.argv[3:]]
    plan, theirs = json.loads((Path(__file__).parent / "plan.json").read_text()), json.loads(place.read_text())
    first, money = journal(folders)
    spans = {arm: W.parse_seeds(span) for arm, span in plan[part].items()}
    rows, few, prints, real = {}, {}, 0, part in ("повтор", "проверка")
    note = hashlib.sha256(("You are a Claude agent, built on Anthropic's Claude Agent SDK." + (Path(__file__).parent / "claude_code_note.txt").read_text(encoding="utf-8")).encode()).hexdigest()[:12]
    for seed in sorted(set().union(*map(set, spans.values()))):
        key = {arm: [f"{seed}|44|{arm}:{LEVEL[arm]}|{role}" for role in CALLS[arm]] for arm in spans}
        key = {arm: keys for arm, keys in key.items() if seed in spans[arm] and all(one in first for one in keys)}
        if not key:
            continue
        t = W.make(seed, fill=44, per_site=20, margin=[5, 40])
        truth = Second.truth_of(t)
        rows[seed] = {}
        for arm, keys in key.items():
            notes = [P.parse_note(first[one]["result"])[0] for one in keys[:-1]]
            for one, role in zip(keys, CALLS[arm]):
                if first[one].get("prompt_sha256"):
                    need(hashlib.sha256(prompt(t, arm, role, notes).encode()).hexdigest(), first[one]["prompt_sha256"], f"поручение {one}")
                    prints += 1
                    if real:
                        need(first[one].get("bench"), note if arm in NOTED else None, f"справка в запросе {one}")
            said, row = Second.answer(first[keys[-1]]["result"], t["sites"]), theirs["по папкам"].get(arm, {}).get(str(seed))
            rows[seed][arm] = int(said is not None and said[0] == Second.argmax(truth)), sum(said[1].get(site) == truth[site] for site in t["sites"]) if said else 0, said[2] or 0.0 if said else 0.0
            if row is None:                                  # ветви, где готово меньше трёх папок, первый код не печатает
                few[arm] = few.get(arm, 0) + 1
                continue
            need(rows[seed][arm][0], row["y"], f"{arm} {seed}: решено")
            need(rows[seed][arm][1], row["exact"], f"{arm} {seed}: точных итогов")
            need(rows[seed][arm][2], row["p"], f"{arm} {seed}: уверенность")
            need(sum(money[one] for one in keys), row["цена"], f"{arm} {seed}: цена")
    full = [row for row in rows.values() if row.keys() == spans.keys()]
    need(len(full), theirs["папок"], "папок, законченных всеми ветвями")
    need([arm for arm, many in few.items() if many > 2 or arm in theirs["ветви"]], [], "папки, которых нет у первого кода")
    for arm, mine in theirs["ветви"].items():
        every = [row[arm] for row in rows.values() if arm in row]
        solved, whole, sure = (sum(column) / len(every) for column in zip(*every))
        for what, one in (("папок", len(every)), ("решено", sum(y for y, *_ in every)), ("доля", solved), ("точных итогов из 6", whole), ("уверенность", sure), ("самообман", sure - solved),
                          ("Брайер", sum((p - y) ** 2 for y, _, p in every) / len(every)), ("Брайер одного числа из прошлого опыта", sum((plan["одно число"][arm] - y) ** 2 for y, *_ in every) / len(every))):
            need(one, mine[what], f"{arm}: {what}")
    need(sum(any(row[arm][0] for arm in theirs["ветви"]) for row in full), theirs["решила хотя бы одна ветвь"], "решила хотя бы одна ветвь")
    for name, mine in theirs["описание"].items():
        one, other = name.split(" − ")
        both = [(row[one][0], row[other][0]) for row in rows.values() if {one, other} <= row.keys()]
        gap, p, low, high = pairs(*zip(*both))
        for what, here, there in (("папок", len(both), mine["папок"]), ("разность", gap, mine["разность"]), ("p", p, mine["p"]), ("низ 95 %", low, mine["интервал"][0]), ("верх 95 %", high, mine["интервал"][1]),
                                  ("только первая", sum(a > b for a, b in both), mine["только первая"]), ("только вторая", sum(a < b for a, b in both), mine["только вторая"])):
            need(here, there, f"{name}: {what}", 1e-5)
    if real or part.startswith("сухой"):
        two, six = [row for row in rows.values() if {"one", "link"} <= row.keys()], [row for row in rows.values() if len(row) == 6]
        couples = [(way + a, way + b) for way in ("", "bare") for a, b in (("link", "one"), ("turn", "link"), ("turn", "one"))] + [(arm, "bare" + arm) for arm in NOTED]
        need(sorted(f"{a} − {b}" for a, b in couples if {a, b} <= theirs["ветви"].keys()), sorted(theirs["описание"]), "какие пары ветвей описаны")
        said = four(two, six, plan["альфа"])
        need(sorted(said), sorted(theirs["проверки"]), "какие проверки посчитаны")
        for name, other in said.items():
            for what, here, there in beside(theirs["проверки"][name], other, name == "повтор" or said["повтор"][3] == "да"):
                need(here, there, f"{name}: {what}", 1e-5)
        other = {"повтор": [row["link"][1] - row["one"][1] for row in two]}
        if len(six) > 2:
            other["без справки"] = [row["barelink"][1] - row["bareone"][1] for row in six]
            other["справка"] = [row["link"][0] + row["bareone"][0] - row["one"][0] - row["barelink"][0] for row in six]
            other["цепочка"] = [(row["turn"][1] + row["bareturn"][1]) / 2 - (row["link"][1] + row["barelink"][1]) / 2 for row in six]
        need(sorted(other), sorted(theirs["другой мерой"]), "другой мерой: какие строки")
        for name, values in other.items():
            mine = theirs["другой мерой"][name]
            for one, there, what in zip(span(values), (mine["среднее"], *mine["интервал"]), ("среднее", "низ", "верх")):
                need(one, there, f"другой мерой, {name}: {what}", 1e-5)
    print(f"второй код: папок {len(rows)}, сверено чисел {count}, из них поручений {prints}; расхождений {len(bad)}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
