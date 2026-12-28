#!/bin/bash
# кеш: o10-cause-photocraft-sum
# ещё кеш: o10-photocraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная photocraft, в списке которой изменено одно — ruzstd+hash; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause photocraft ruzstd+hash" "again.py photocraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
