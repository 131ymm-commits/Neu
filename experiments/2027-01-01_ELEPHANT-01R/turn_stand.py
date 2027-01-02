"""СЛОН-01R: тот ли стенд, что в архиве. Сравнивает головы группы на ОДИНАКОВЫХ поручениях: вход в токенах и длину размышлений.

  turn_stand.py ИТОГ.json ПАПКА_ОТВЕТОВ …

Правило, записанное до прогона. Мера — среднее ln(размышления теперь / в архиве) по читателям группы, поручения слово в слово те же. Без строки и
справки Claude Code, в первой пробе, вышло −0,367 (40 пар, ошибка 0,079). Граница — посередине между этим числом и нулём: выше −0,18 — стенд
восстановлен, иначе нет. Доля решённых здесь не правило: десяти папок для неё мало.
"""
import gzip
import json
import math
import statistics as st
import sys
from pathlib import Path

import old
import turn_analyze as X
import turn_prompts as T

EDGE = -0.18
archive = {}
for part in ("pilot", "test"):
    for line in gzip.open(old.OLD / part / "calls.jsonl.gz", "rt", encoding="utf-8"):
        row = json.loads(line)
        if row["status"] == "ответ":
            archive.setdefault(row["key"], row)
rows, tries = X.load(list(map(Path, sys.argv[2:])))
found = {}
for name, bench in (("без справки Claude Code", None), ("со справкой", T.BENCH)):
    mine = {key: row for key, row in rows.items() if row.get("bench") == bench and key.split("|")[2] == "link:medium"}
    pairs = [(row, archive[key]) for key, row in mine.items() if key.split("|")[3].startswith("h") and key in archive and archive[key]["prompt_sha256"] == row["prompt_sha256"]]
    if not pairs:
        continue
    logs = [math.log(max(new["thinking"], 1) / max(was["thinking"], 1)) for new, was in pairs]
    seeds = sorted({int(key.split("|")[0]) for key in mine})
    span = {"link": ",".join(map(str, seeds))}
    now, lost = X.table(span, mine)
    was, _ = X.table(span, archive, share=1.0)
    found[name] = {"папок": len(seeds), "не хватает": lost, "пар": len(pairs), "разность входа, токенов": sorted({was_["inp"] - new["inp"] for new, was_ in pairs}),
                   "ln(размышления к архиву)": st.mean(logs), "ошибка": st.stdev(logs) / math.sqrt(len(logs)), "в разах": math.exp(st.mean(logs)),
                   "решено теперь": sum(one["y"] for one in now["link"].values()), "решено в архиве": sum(one["y"] for one in was["link"].values()),
                   "точных итогов из 6 теперь": st.mean(one["exact"] for one in now["link"].values()), "в архиве": st.mean(one["exact"] for one in was["link"].values()),
                   "цена папки теперь, обычная": st.mean(one["цена"] for one in now["link"].values()), "цена в архиве": st.mean(one["цена"] for one in was["link"].values())}
here = found.get("со справкой")
verdict = "нет данных" if not here else "стенд восстановлен" if here["ln(размышления к архиву)"] > EDGE and here["разность входа, токенов"] == [0] else "стенд НЕ восстановлен"
Path(sys.argv[1]).write_text(json.dumps(found | {"граница": EDGE, "итог": verdict, "попытки": tries}, ensure_ascii=False, indent=1))
print(json.dumps(found, ensure_ascii=False, indent=1))
print("ИТОГ:", verdict)
