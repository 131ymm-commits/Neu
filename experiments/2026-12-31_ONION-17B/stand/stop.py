"""Числа отчёта об остановке — в один файл. Только готовые записи прогона и номера случаев чужого стенда; сами случаи никуда не пишутся.

stop.py КЛОН_MIRRORCODE ИТОГ.json. «Заработала» — первое состояние программы, которое прошло не меньше половины открытых случаев.
"""
from __future__ import annotations

import json
import lzma
import re
import sys
from math import comb
from pathlib import Path

import cases
import total

HOME = Path(__file__).resolve().parents[3]
ROOT = HOME / "gha_out"
RUNS, AFTER = ROOT / "onion17b_main" / "first", ROOT / "onion17b_stop"


def share(hits: int, whole: int, side: str) -> float:
    """Граница точного интервала 95 % для доли (Клоппер — Пирсон), делением пополам."""
    tail = (lambda p: sum(comb(whole, k) * p**k * (1 - p) ** (whole - k) for k in range(hits, whole + 1)) < 0.025) if side == "низ" else (
        lambda p: sum(comb(whole, k) * p**k * (1 - p) ** (whole - k) for k in range(hits + 1)) > 0.025)
    low, high = 0.0, 1.0
    for _ in range(60):
        half = (low + high) / 2
        low, high = (half, high) if tail(half) else (low, half)
    return low


def data(row: dict) -> bytes:
    return row["case"]["stdin"].encode("utf-8", "surrogateescape") + b"".join(cases.inside(file) for file in row["case"]["files"].values())


SIGNS = {"байт вне ASCII": lambda row: any(byte > 127 for byte in data(row)), "байт 0x0b или 0x0c": lambda row: bool({11, 12} & set(data(row))), "цвет": lambda row: "\x1b[" in row["stdout"]}


def main() -> None:
    mirror, out = Path(sys.argv[1]), Path(sys.argv[2])
    steps, looked = (json.loads((AFTER / name).read_text()) for name in ("steps.json", "looked.json"))
    rows, seen = {}, {}
    for path in sorted(RUNS.glob("*/run.json")):
        run, name = json.loads(path.read_text()), path.parent.name
        prog, closed, right = run["программа"], run["случаев"]["закрытые"], run["верно"]["закрытые"]
        records = steps[name]["рекорды"]
        first, full = next(record for record in records if record[1] >= 0.5), next(record for record in records if record[1] == 1)
        late = next(record for record in records if record[2] >= records[-1][2])
        every = {row["id"]: row for row in cases.load(mirror, prog)}
        missed = [every[key] for key in json.loads(lzma.decompress((path.parent / "got.json.xz").read_bytes()))["вышло"]]
        assert len(missed) == closed - right, name
        hers = sum(row["hidden"] for row in cases.sides(list(every.values()), prog)[1])
        rows[prog] = {"строк": run["строк"], "центов": round(100 * run["цена"], 2), "доля предела": round(run["цена"] / 0.25, 3), "конец": run["конец"],
                      "открытых": run["случаев"]["открытые"], "открытых верно": run["верно"]["открытые"], "закрытых": closed, "закрытых верно": right, "промахов": closed - right, "доля промахов": round((closed - right) / closed, 4),
                      "не успели за 2 секунды": run["опоздали"]["закрытые"], "заработала, центов": round(100 * first[0], 2), "открытых тогда": round(first[1], 4), "все открытые, центов": round(100 * full[0], 2),
                      "закрытые больше не росли после, центов": round(100 * late[0], 2), "сводок памяти": run["сводок"], "проверок просила": run["счетов"],
                      "спрятано авторами": hers, "из них верно": hers - sum(row["hidden"] for row in missed), "промахи: случай спрятан авторами": sum(row["hidden"] for row in missed), "промахи: случай спрятан жребием": sum(not row["hidden"] for row in missed),
                      "база": {key: looked[name][key] for key in ("команд с базой", "открыты", "скопированы", "в деле", "без дела", "строк из базы в деле")}, "пакеты": looked[name]["пакеты"]}
        if prog == "hexyl":
            opened, _ = cases.sides(list(every.values()), prog)
            before = [row for row in every.values() if not row["hidden"]]
            seen = {"открытых случаев у авторов": len(before), "осталось после жребия": len(opened),
                    "о чём промахи": {what: {"открытых примеров у авторов": sum(map(has, before)), "осталось после жребия": sum(map(has, opened)), "промахов": sum(map(has, missed))} for what, has in SIGNS.items()},
                    "промахов без этих трёх причин": sum(not any(has(row) for has in SIGNS.values()) for row in missed)}
    money = {}
    for signs, text in re.findall(r"знаков на слово (\S+),.*?\n(.*?)(?=\nзнаков|\Z)", (AFTER / "where.txt").read_text(), re.S):
        last = next(line for line in text.splitlines() if line.strip().startswith("вместе"))
        money[signs] = {kind.strip(): int(value) for kind, value in re.findall(r"\| ([^|]+?) (\d+) %", last)}
    whole = lambda key: sum(row[key] for row in rows.values())
    spent = json.loads((RUNS / "purse.json").read_text())
    jobs = total.spent(HOME)
    base, main_run = jobs["onion17b_digest"], jobs["onion17b_main"]
    used = [prog for prog, row in rows.items() if row["база"]["в деле"]]
    out.write_text(json.dumps({
        "программы": rows,
        "вместе": {"строк": whole("строк"), "центов": round(100 * spent["потрачено"], 2), "закрытых": whole("закрытых"), "закрытых верно": whole("закрытых верно"), "промахов": whole("промахов"), "спрятано авторами": whole("спрятано авторами"), "из них верно": whole("из них верно"),
                   "средняя доля промахов": round(whole("доля промахов") / len(rows), 4), "строк из базы в деле": sum(row["база"]["строк из базы в деле"] for row in rows.values()),
                   "промахи: случай спрятан жребием": whole("промахи: случай спрятан жребием"), "промахи: случай спрятан авторами": whole("промахи: случай спрятан авторами")},
        "остановка": {"куски в деле": used, "нужно": 2, "интервал 95 % для доли": [round(share(len(used), len(rows), side), 4) for side in ("низ", "верх")]},
        "деньги, %": money, "жребий и hexyl": seen, "кошелёк основного прогона": {key: spent[key] for key in ("предел", "потрачено", "вызовов")},
        "весь опыт, долларов": {"пробы": round(sum(jobs.values()) - base - main_run, 4), "база": round(base, 4), "основной прогон": round(main_run, 4), "всего": round(sum(jobs.values()), 4), "предел": total.STOP}}, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
