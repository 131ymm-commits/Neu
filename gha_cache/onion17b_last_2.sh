#!/bin/bash
# кеш: onion17
# вместе: 20
# ONION-17, после закрытия слабых мест: порчи трёх файлов, чьи проверки или код изменились после общего счёта, часть 2 из 4,
# и 30 тысяч новых спорных архивов против GNU tar 1.35. Бесплатно.
bash experiments/2026-12-31_ONION-17/run/again.sh "$1" 2 4 30000 22000000 \
  pieces/targz/src/cli.rs pieces/tarnum/src/field.rs pieces/unpack/src/disk.rs
