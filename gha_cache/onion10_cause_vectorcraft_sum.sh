#!/bin/bash
# кеш: o10-cause-vectorcraft-sum
# ещё кеш: o10-vectorcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины расхождения: раздельная vectorcraft, в списке которой изменено одно — ruzstd+hash; те же спорные вопросы. Ответит как химера — причина названа верно. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause vectorcraft ruzstd+hash" "again.py vectorcraft 3 причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
