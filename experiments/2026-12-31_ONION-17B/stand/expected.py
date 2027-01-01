"""Исходы ожиданий В1–В14 проб и базы. Считает код, руками ничего не решается. Из корня репозитория: python3 -B experiments/2026-12-31_ONION-17B/stand/expected.py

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
    folders = [str(OUT / name / "runs") for name in ("onion17b_pilot2", "onion17b_pilot3", "onion17b_pilot2b")]
    plain, again, ours = (tally.load([folder]) for folder in folders)
    fifth = tally.load([str(OUT / "onion17b_pilot5" / "runs")])
    path = OUT / "onion17b_digest" / "base" / "digest.json"
    base = json.loads(path.read_text()) if path.exists() else None
    shares, prices = {row["программа"]: tally.missed(row) for row in plain}, [row["цена"] for row in plain]
    done = base is not None and (len(ours) == 1 or not base["база готова"])      # база не принята — третьего шага и не должно быть
    found = {
        "В1": len(plain) == 2 and not tally.fallen(folders) and not any(row["конец"] in tally.SPOILED for row in plain + again + ours) if done or tally.fallen(folders) else None,
        "В2": 0.06 <= mean(prices) <= 0.15 if len(plain) == 2 else None,
        "В3": any(row["конец"].startswith("предел") for row in plain) if len(plain) == 2 else None,
        "В4": mean(shares.values()) > 0.25 if len(plain) == 2 else None,
        "В5": shares["cprepro"] > 0.30 if "cprepro" in shares else None,
        "В6": base["база готова"] and len(base["куски"]) >= 10 if base else None,
        "В7": base["потрачено"] > 1.8 if base else None,
        "В8": all(row["куски"] for row in ours) if ours else None,
        "В9": again[0]["верно"]["закрытые"] > 0 if again else None,
        "В10": again[0]["счетов"] > 1 and again[0]["сводок"] == again[0]["счетов"] - 1 if again else None,
        "В11": tally.missed(again[0]) < 0.70 if again else None,
        "В12": again[0]["конец"].startswith("предел") if again else None,
        "В13": len(fifth[0]["куски"]) >= 1 if fifth else None,
        "В14": len(fifth[0]["куски"]) >= 2 if fifth else None,
    }
    rows = {f"{row['программа']}-{row['ветвь']}" + ", ещё раз" * (row in again): {"промахов": round(tally.missed(row), 4), "случаев": row["случаев"]["закрытые"], "цена": round(row["цена"], 4), "конец": row["конец"], "вызовов": row["использовано вызовов инструментов"],
                                                 "счетов": row["счетов"], "строк": row["строк"], "пакеты": row["пакеты"], "куски": row["куски"]} for row in plain + again + ours + fifth}
    what = {"исходы": found, "прогоны": rows, "база": base and {"цена": round(base["потрачено"], 4), "кусков": len(base["куски"]), "куски": base["куски"], "выброшены": base["выброшены"], "взято после": base["взято после"]},
            "потрачено на пробу": round(sum(row["цена"] for row in plain + again + ours + fifth), 4)}
    (HOME / "pilot2.json").write_text(json.dumps(what, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(what, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
