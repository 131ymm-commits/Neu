#!/bin/bash
# Видит ли прогон на дрожь саму дрожь: то же самое с прежней проверкой unpack, которая зависела от часов. steady_old.sh ПАПКА_ИТОГА
set -eo pipefail
OUT=$PWD/$1; W=$(mktemp -d); cp -r onion/targz "$W/targz"
git show b58ecc62:onion/targz/pieces/unpack/tests/sample.rs > "$W/targz/pieces/unpack/tests/sample.rs"
bash experiments/2026-12-31_ONION-17/run/box.sh steady.sh "$W/targz" whole 300 | tee "$OUT/old_whole.txt"
