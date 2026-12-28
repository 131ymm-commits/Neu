#!/bin/bash
# кеш: o10-chimera
# вместе: 20
# начало: пусто
# ONION-10: химера из восемнадцати программ и те же программы по одной из общей базы; место, карта кусков, память, запуск (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many" "measure.py"
find ~/neu-cache/x -mindepth 1 -maxdepth 1 ! -name обычная -exec rm -rf {} +          # судье нужна только обычная; кеш хранилища не резиновый
