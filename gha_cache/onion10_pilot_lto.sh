#!/bin/bash
# кеш: o10-pilot-lto
# вместе: 2
# начало: пусто
# ONION-10: те же три программы, сборка со сквозной оптимизацией, как у издателя (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many gridcraft cadcraft soundcraft +lto"
