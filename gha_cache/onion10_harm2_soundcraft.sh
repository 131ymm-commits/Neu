#!/bin/bash
# кеш: o10-harms-52368821004
# ещё кеш: o10-soundcraft
# вместе: 3
# начало: пусто
# ONION-10: проверка судьи на soundcraft — раздельная программа, химера из трёх и десять порч, теперь каждая отдельно (план — experiments/2026-12-28_ONION-10/PLAN.md, §5; DEVIATIONS.md, п. 13). Бесплатно. Попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree soundcraft" "judge.py soundcraft обычная 'порча 1' 'порча 2' 'порча 3' 'порча 4' 'порча 5' 'порча 6' 'порча 7' 'порча 8' 'порча 9' 'порча 10'"
