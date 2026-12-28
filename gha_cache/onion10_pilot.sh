#!/bin/bash
# кеш: o10-pilot
# вместе: 2
# начало: пусто
# ONION-10: пробная химера из трёх программ, замеры и десять порч для проверки судьи (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many gridcraft cadcraft soundcraft" "measure.py gridcraft cadcraft soundcraft" "harm.py 10 1012 gridcraft cadcraft soundcraft"
