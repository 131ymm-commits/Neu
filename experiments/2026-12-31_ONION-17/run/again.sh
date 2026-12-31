#!/bin/bash
# Повтор порч на раннере: again.sh ПАПКА_ИТОГА ЧАСТЬ ВСЕГО
set -eo pipefail
OUT=$PWD/$1
W=$(mktemp -d); mkdir "$W/out"
cp -r onion/targz "$W/targz"
bash experiments/2026-12-31_ONION-17/run/box.sh again_box.sh "$W" "$2" "$3"
cp "$W"/out/* "$OUT/"
