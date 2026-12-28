#!/bin/bash
# кеш: o10-ask
# ещё кеш: o10-materialcraft
# вместе: 18
# начало: пусто
# ONION-10: вопросы судье для materialcraft — по одной раздельной программе, и какие из них годны (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree materialcraft" "asks.py materialcraft" "judge.py materialcraft own"
