#!/bin/bash
# кеш: o10-chimera3-52409596679
# ещё кеш: o10-lightcraft
# вместе: 18
# начало: пусто
# ONION-10: один шаткий ответ lightcraft (поиск царапин на снимке) повторяется шестьдесят раз у отдельной программы, у неё же из общей базы и у последней химеры (DEVIATIONS.md, п. 52). Бесплатно. Круг 3, попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree lightcraft" "again.py lightcraft 60"
