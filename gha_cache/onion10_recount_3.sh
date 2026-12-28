#!/bin/bash
# кеш: o10-three-names
# вместе: 20
# ONION-10, † сверх плана: счёт копий для трёх программ заново по сохранённым таблицам имён — метки пакетов короче 16 цифр теперь читаются верно (run/copies.py). Бесплатно. Попытка 1.
KEEP=names bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "copies.py gridcraft cadcraft soundcraft"
