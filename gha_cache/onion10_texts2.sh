#!/bin/bash
# кеш: o10-texts
# вместе: 20
# начало: пусто
# ONION-10, † сверх плана: тот же вес исходного текста, но по каждому пакету — чтобы сложить, сколько его было бы у программ порознь (run/texts.py). Без сборки. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py many +list +text"
rm -f ~/neu-cache/.save
