#!/bin/bash
# кеш: o10-three-names
# вместе: 20
# начало: пусто
# ONION-10, † сверх плана: почему в готовых файлах общего мало — копии одной и той же функции в пробной химере из трёх программ (run/copies.py). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many gridcraft cadcraft soundcraft" "copies.py gridcraft cadcraft soundcraft"
rm -rf ~/neu-cache/x          # в кеше остаются только таблицы имён
