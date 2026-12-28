#!/bin/bash
# кеш: o10-harms
# вместе: 20
# начало: пусто
# ONION-10: десять порч заново, теперь каждая отдельно: в попытке из onion10_pilot прежние порчи оставались в следующих химерах (план — experiments/2026-12-28_ONION-10/PLAN.md, §5; DEVIATIONS.md, п. 13). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many gridcraft cadcraft soundcraft" "harm.py 10 1012 gridcraft cadcraft soundcraft"
