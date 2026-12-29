#!/bin/bash
# кеш: o10-chimera3-52409596679
# ещё кеш: o10-texturecraft
# вместе: 18
# начало: пусто
# ONION-10: судья для texturecraft — раздельная программа, химера из восемнадцати и та же программа из общей базы, каждая дважды (план — experiments/2026-12-28_ONION-10/PLAN.md, §5). Бесплатно. Круг 3, попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree texturecraft" "judge.py texturecraft обычная О"
