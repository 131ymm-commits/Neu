"""СЛОН-01R: пересчёт итогов вторым кодом. Из анализа сюда не взято ничего: правда читается из текста записок (elephant_check), ответ
разбирается регулярными выражениями (recheck из ELEPHANT-01), проверки и слова вердиктов написаны заново по словам плана.

  turn_recheck.py ЧАСТЬ_ПЛАНА ИТОГ_АНАЛИЗА.json ПАПКА_ОТВЕТОВ …      код 0 — расхождений нет

Заодно каждое поручение собирается заново из зерна и записанных записок, его отпечаток сверяется с журналом вызовов.
Генератор папок, разрез по отделам и тексты поручений общие: проверяется счёт, а не смысл мер.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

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


def need(one, other, what: str, eps: float = 1e-6) -> None:
    global count
    count += 1
    if one != other and not (isinstance(one, (int, float)) and isinstance(other, (int, float)) and abs(one - other) <= eps):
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


def pairs(first: list[int], second: list[int]) -> tuple[float, float]:
    """Разность долей и точная двусторонняя проверка знаков."""
    up, down = sum(a > b for a, b in zip(first, second)), sum(a < b for a, b in zip(first, second))
    tail = sum(Fraction(math.comb(up + down, i), 2 ** (up + down)) for i in range(min(up, down) + 1))
    return (up - down) / len(first), float(min(Fraction(1), 2 * tail))


def sign_test(first: list[int], second: list[int], level: float, words: tuple[str, str]) -> tuple[float, float, str]:
    gap, p = pairs(first, second)
    return gap, p, "не решено" if p >= level else words[0] if gap > 0 else words[1]


def span(values: list[float]) -> tuple[float, float, float]:
    """Среднее и его 95 % по Стьюденту."""
    middle = sum(values) / len(values)
    wide = float(students.ppf(0.975, len(values) - 1)) * math.sqrt(sum((one - middle) ** 2 for one in values) / (len(values) - 1) / len(values))
    return middle, middle - wide, middle + wide


def four(two: list[dict], six: list[dict], level: float) -> dict:
    """Четыре проверки по словам плана: {имя: (среднее или разность, p, p по Холму, слово)}. Папка — {ветвь: (решено, точных итогов)}.
    two — папки с обеими ветвями первой ступени, six — со всеми шестью."""
    gap, p, word = sign_test([row["link"][0] for row in two], [row["one"][0] for row in two], level, ("да", "наоборот"))
    said = {"повтор": (gap, p, p, word)}
    if len(six) < 3:
        return said
    raw = {"без справки": pairs([row["barelink"][0] for row in six], [row["bareone"][0] for row in six])}
    for name, values in (("справка", [(row["link"][1] - row["one"][1]) - (row["barelink"][1] - row["bareone"][1]) for row in six]),
                         ("цепочка", [((row["turn"][0] - row["link"][0]) + (row["bareturn"][0] - row["barelink"][0])) / 2 for row in six])):
        middle = sum(values) / len(values)
        error = math.sqrt(sum((one - middle) ** 2 for one in values) / (len(values) - 1) / len(values))
        raw[name] = (middle, 2 * float(students.sf(abs(middle) / error, len(values) - 1)) if error else float(middle == 0))
    order = sorted(raw, key=lambda name: raw[name][1])
    for name, (up, down) in {"без справки": ("да", "наоборот"), "справка": ("усиливает", "ослабляет"), "цепочка": ("помогает", "мешает")}.items():
        place = order.index(name)                            # Холм: наибольшее из (3 − i)·p(i) по всем, кто не дальше
        holm = min(1.0, max((3 - i) * raw[order[i]][1] for i in range(place + 1)))
        said[name] = (*raw[name], holm, "не решено" if holm >= level else up if raw[name][0] > 0 else down)
    return said


def main() -> None:
    part, place, folders = sys.argv[1], Path(sys.argv[2]), [Path(word) for word in sys.argv[3:]]
    plan, theirs = json.loads((Path(__file__).parent / "plan.json").read_text()), json.loads(place.read_text())
    first, money = journal(folders)
    spans = {arm: W.parse_seeds(span) for arm, span in plan[part].items()}
    rows, prints, real = {}, 0, part in ("повтор", "проверка")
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
            said, row = Second.answer(first[keys[-1]]["result"], t["sites"]), theirs["по папкам"][arm][str(seed)]
            rows[seed][arm] = int(said is not None and said[0] == Second.argmax(truth)), sum(said[1].get(site) == truth[site] for site in t["sites"]) if said else 0
            need(rows[seed][arm][0], row["y"], f"{arm} {seed}: решено")
            need(rows[seed][arm][1], row["exact"], f"{arm} {seed}: точных итогов")
            need(said[2] or 0.0 if said else 0.0, row["p"], f"{arm} {seed}: уверенность")
            need(sum(money[one] for one in keys), row["цена"], f"{arm} {seed}: цена")
    full = [row for row in rows.values() if row.keys() == spans.keys()]
    need(len(full), theirs["папок"], "папок, законченных всеми ветвями")
    for arm in theirs["ветви"]:
        need(sum(row[arm][0] for row in rows.values() if arm in row), theirs["ветви"][arm]["решено"], f"{arm}: решено всего")
    if real or part.startswith("сухой"):
        two, six = [row for row in rows.values() if {"one", "link"} <= row.keys()], [row for row in rows.values() if len(row) == 6]
        said = four(two, six, plan["альфа"])
        need(sorted(said), sorted(theirs["проверки"]), "какие проверки посчитаны")
        for name, (gap, p, holm, word) in said.items():
            mine = theirs["проверки"][name]
            need(gap, mine.get("разность", mine.get("среднее")), f"{name}: разность")
            need(p, mine["p"], f"{name}: p", 1e-5)
            need(holm, mine.get("p по Холму", mine["p"]), f"{name}: p по Холму", 1e-5)
            need(word, mine["итог"], f"{name}: итог")
            need(name == "повтор" or said["повтор"][3] == "да", mine["вердикт"], f"{name}: вердикт или описание")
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
