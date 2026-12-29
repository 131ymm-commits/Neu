#!/bin/bash
# кеш: o10-chimera3-52409596679
# ещё кеш: o10-wordcraft
# вместе: 18
# начало: пусто
# ONION-10: шесть шатких ответов wordcraft (чтение вслух) повторяются сто двадцать раз у раздельной программы, у неё же из общей базы и у химеры; спорные файлы сохраняются (план — experiments/2026-12-28_ONION-10/PLAN.md, §5). Бесплатно. Круг 3, попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree wordcraft" "again.py wordcraft 120"
