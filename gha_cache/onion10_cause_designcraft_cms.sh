#!/bin/bash
# кеш: o10-cause-designcraft-cms
# ещё кеш: o10-designcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная designcraft, в списке которой изменено одно — craft-image-codecs+cms; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause designcraft craft-image-codecs+cms" "again.py designcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
