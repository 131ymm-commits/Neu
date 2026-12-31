#!/bin/bash
# Основной прогон на раннере: main.sh ПАПКА_ИТОГА mutants|situations|judges ЧАСТЬ ВСЕГО
set -eo pipefail
OUT=$PWD/$1; shift
rm -f "$OUT"/*.json*  # ответы прошлой попытки лежат в истории; если эта не дойдёт до конца, старые не должны сойти за новые
W=$(mktemp -d)
cp -r onion/targz "$W/targz"; mkdir "$W/out"
bash experiments/2026-12-31_ONION-17/run/box.sh part.sh "$W" "$@" || echo "часть не закончена"
cp "$W"/out/* "$OUT/"
