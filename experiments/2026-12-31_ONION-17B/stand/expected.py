"""Исходы ожиданий В1–В9 второй пробы и базы. Считает код, руками ничего не решается. Из корня репозитория: python3 -B experiments/2026-12-31_ONION-17B/stand/expected.py

Чего ещё нет, про то стоит null. Итог — experiments/2026-12-31_ONION-17B/pilot2.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

import tally

HOME = Path(__file__).resolve().parent.parent
OUT = HOME.parent.parent / "gha_out"


def main() -> None:
    plain, ours = tally.load([str(OUT / "onion17b_pilot2" / "runs")]), tally.load([str(OUT / "onion17b_pilot2b" / "runs")])
    path = OUT / "onion17b_digest" / "base" / "digest.json"
    base = json.loads(path.read_text()) if path.exists() else None
    shares, prices = {row["программа"]: tally.missed(row) for row in plain}, [row["цена"] for row in plain]
    found = {
        "В1": len(plain) == 3 and len(ours) == 2 and base is not None and not any(row["конец"] in tally.SPOILED for row in plain + ours) if ours else None,
        "В2": 0.06 <= mean(prices) <= 0.15 if len(plain) == 3 else None,
        "В3": any(row["конец"].startswith("предел") for row in plain) if len(plain) == 3 else None,
        "В4": mean(shares.values()) > 0.25 if len(plain) == 3 else None,
        "В5": shares["cprepro"] > 0.30 if "cprepro" in shares else None,
        "В6": shares["brotlid"] <= 0.05 if "brotlid" in shares else None,
        "В7": base["база готова"] and len(base["куски"]) >= 10 if base else None,
        "В8": base["потрачено"] > 1.8 if base else None,
        "В9": all(row["куски"] for row in ours) if len(ours) == 2 else None,
    }
    rows = {f"{row['программа']}-{row['ветвь']}": {"промахов": round(tally.missed(row), 4), "случаев": row["случаев"]["закрытые"], "цена": round(row["цена"], 4), "конец": row["конец"], "вызовов": row["использовано вызовов инструментов"],
                                                 "счетов": row["счетов"], "строк": row["строк"], "пакеты": row["пакеты"], "куски": row["куски"]} for row in plain + ours}
    what = {"исходы": found, "прогоны": rows, "база": base and {"цена": round(base["потрачено"], 4), "кусков": len(base["куски"]), "куски": base["куски"], "выброшены": base["выброшены"], "взято после": base["взято после"]},
            "потрачено на пробу": round(sum(row["цена"] for row in plain + ours), 4)}
    (HOME / "pilot2.json").write_text(json.dumps(what, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(what, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
