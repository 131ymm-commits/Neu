#!/bin/bash
# кеш: o10-own-check
# вместе: 20
# начало: пусто
# ONION-10, второй круг: те же копии рядом, но вместо сборки — одна проверка компилятором: все ошибки сразу и раньше, чем у полной сборки (onion10_chimera3). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many +check +common +own"
