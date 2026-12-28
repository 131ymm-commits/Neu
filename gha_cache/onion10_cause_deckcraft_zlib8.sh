#!/bin/bash
# кеш: o10-cause-deckcraft-zlib8
# ещё кеш: o10-deckcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения ещё раз: в первой (onion10_cause_deckcraft_zlib) вместе с переключателем стояла версия zlib-rs 0.6.10, с которой не собран ни один сосед. Здесь переключатель тот же, а zlib-rs — как у соседей, 0.6.8. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause deckcraft zlib-rs=0.6.8 flate2+zlib-rs" "again.py deckcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
