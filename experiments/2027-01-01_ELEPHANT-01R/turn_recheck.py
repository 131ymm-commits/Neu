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
GAVE_UP = "четыре остановки защитой"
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


def four(rows: dict[int, dict[str, int]], level: float) -> dict[str, tuple[float, float, str]]:
    """Четыре проверки по словам плана: {имя: (разность, p, слово)}."""
    one, link, parts = ([row[arm] for row in rows.values()] for arm in ("one", "link", "parts"))
    gains = [c - (a + b) / 2 for a, b, c in zip(one, link, parts)]
    size, mean = len(gains), sum(gains) / len(gains)
    error = math.sqrt(sum((gain - mean) ** 2 for gain in gains) / (size - 1) / size)
    whose = (mean, 2 * float(students.sf(abs(mean) / error, size - 1)) if error else float(mean == 0))
    said = {}
    for name, (gap, p), words in (("повтор", pairs(link, one), ("да", "наоборот")), ("чей выигрыш", whose, ("раскладка", "отдельные чтения")),
                                  ("добавляют отдельные чтения", pairs(link, parts), ("да", "наоборот")), ("помогает раскладка", pairs(parts, one), ("да", "наоборот"))):
        said[name] = (gap, p, "не решено" if p >= level else words[0] if gap > 0 else words[1])
    return said


def main() -> None:
    part, place, folders = sys.argv[1], Path(sys.argv[2]), [Path(word) for word in sys.argv[3:]]
    plan, theirs = json.loads((Path(__file__).parent / "plan.json").read_text()), json.loads(place.read_text())
    first, money = journal(folders)
    spans = {arm: W.parse_seeds(span) for arm, span in plan[part].items()}
    rows, stopped, prints = {}, set(), 0
    for seed in sorted(set.intersection(*map(set, spans.values()))):
        key = {arm: [f"{seed}|44|{arm}:{LEVEL[arm]}|{role}" for role in CALLS[arm]] for arm in spans}
        if any(one not in first for keys in key.values() for one in keys):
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
            said, row = Second.answer(first[keys[-1]]["result"], t["sites"]), theirs["по папкам"][arm][str(seed)]
            rows[seed][arm] = int(said is not None and said[0] == Second.argmax(truth))
            need(rows[seed][arm], row["y"], f"{arm} {seed}: решено")
            need(said[2] or 0.0 if said else 0.0, row["p"], f"{arm} {seed}: уверенность")
            need(sum(said[1].get(site) == truth[site] for site in t["sites"]) if said else 0, row["exact"], f"{arm} {seed}: точных итогов")
            need(sum(money[one] for one in keys), row["цена"], f"{arm} {seed}: цена")
            if arm == "parts" and any(first[one].get("reason") == GAVE_UP for one in keys):
                stopped.add(seed)
    need(len(rows), theirs["папок"], "число папок")
    for arm in spans:
        need(sum(row[arm] for row in rows.values()), theirs["ветви"][arm]["решено"], f"{arm}: решено всего")
    if part == "проверка":
        said = four(rows, plan["альфа"])
        calm = {seed: row for seed, row in rows.items() if seed not in stopped}
        again = four(calm, plan["альфа"]) if stopped and len(calm) > 2 else {}
        for name, (gap, p, word) in said.items():
            against = {"чей выигрыш": "отдельные чтения", "добавляют отдельные чтения": "да", "помогает раскладка": "наоборот"}.get(name)
            if stopped and word == against and (name not in again or again[name][2] != against):        # соперник проиграл из-за защиты модели, а не потому, что хуже читает
                word = "не решено"
            mine = theirs["проверки"][name]
            need(gap, mine.get("разность", mine.get("среднее")), f"{name}: разность")
            need(p, mine["p"], f"{name}: p", 1e-5)
            need(word, mine["итог"], f"{name}: итог")
            need(name == "повтор" or said["повтор"][2] == "да", mine["вердикт"], f"{name}: вердикт или описание")
    print(f"второй код: папок {len(rows)}, сверено чисел {count}, из них поручений {prints}; расхождений {len(bad)}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
