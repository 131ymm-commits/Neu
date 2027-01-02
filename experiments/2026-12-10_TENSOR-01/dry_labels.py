#!/usr/bin/env python3
"""ТЕНЗОР-01, только сухой прогон итога (FINAL=0; совет 92): разметка из пилотов 2 и 3 (контроли идей и украшений)
плюс метки клетки Мерсенна из пилота 2 под номером плана F4 — так проверяется сшивка ключей разметки с клетками теста.
У A3 (C9) меток нет — проверка ветки «нет двух меток».
Запуск: dry_labels.py pilot2/labels.json pilot3/labels.json OUT.json"""
import json
import sys

a = json.load(open(sys.argv[1], encoding="utf-8"))
b = json.load(open(sys.argv[2], encoding="utf-8"))
items = a["items"] + b["items"]
items += [dict(it, key="F4") for it in a["items"] if it["key"] == "cells/InfPrimes/groups_mersenne.lean"]
json.dump({"items": items, "lost": []}, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False)
print("разметка сухого прогона:", len(items), "ответов")
