#!/bin/bash
# кеш: o10-cause-deckcraft-zlib
# ещё кеш: o10-deckcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная deckcraft, в списке которой изменено одно — zlib-rs=0.6.10, flate2+zlib-rs; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause deckcraft zlib-rs=0.6.10 flate2+zlib-rs" "again.py deckcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
