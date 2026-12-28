#!/bin/bash
# кеш: o10-pilot-52351535917
# ещё кеш: o10-soundcraft
# вместе: 3
# начало: пусто
# ONION-10: репетиция судьи на soundcraft — раздельная программа и она же, собранная отдельным файлом из базы трёх программ; химеры здесь нет (план — experiments/2026-12-28_ONION-10/PLAN.md, §5). Бесплатно. Попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree soundcraft" "judge.py soundcraft О"
