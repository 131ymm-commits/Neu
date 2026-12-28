#!/bin/bash
# кеш: o10-ask
# ещё кеш: o10-craft-anything
# вместе: 18
# начало: пусто
# ONION-10: вопросы судье для craft-anything — по одной раздельной программе, и какие из них годны (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree craft-anything" "asks.py craft-anything" "judge.py craft-anything own"
