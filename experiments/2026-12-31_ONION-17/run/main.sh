#!/bin/bash
# Основной прогон на раннере: main.sh ПАПКА_ИТОГА mutants|situations|judges ЧАСТЬ ВСЕГО
set -eo pipefail
OUT=$PWD/$1; shift
W=$(mktemp -d)
cp -r onion/targz "$W/targz"; mkdir "$W/out"
bash experiments/2026-12-31_ONION-17/run/box.sh part.sh "$W" "$@" || echo "часть не закончена"
cp "$W"/out/* "$OUT/"
