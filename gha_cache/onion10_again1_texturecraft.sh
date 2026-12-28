#!/bin/bash
# кеш: o10-chimera-52354161989
# ещё кеш: o10-texturecraft
# вместе: 18
# начало: пусто
# ONION-10: расхождения texturecraft повторяются пять раз у раздельной программы, у неё же из общей базы и у химеры; спорные файлы сохраняются (план — experiments/2026-12-28_ONION-10/PLAN.md, §5). Бесплатно. Круг 1, попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree texturecraft" "again.py texturecraft 5"
