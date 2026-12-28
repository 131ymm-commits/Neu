#!/bin/bash
# кеш: o10-ask
# ещё кеш: o10-figcraft
# вместе: 18
# начало: пусто
# ONION-10: вопросы судье для figcraft — по одной раздельной программе, и какие из них годны (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 2: команды читаются и из простого текста.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree figcraft" "asks.py figcraft" "judge.py figcraft own"
