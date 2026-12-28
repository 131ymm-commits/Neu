#!/bin/bash
# кеш: o10-cause-soundcraft-enc
# ещё кеш: o10-soundcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная soundcraft, в списке которой изменено одно — craft-audio+aac-encode+mp3-encode+vorbis-encode; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause soundcraft craft-audio+aac-encode+mp3-encode+vorbis-encode" "again.py soundcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
