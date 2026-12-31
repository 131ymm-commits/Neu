#!/bin/bash
# Те же архивы, которые люди раздают, после починки: на диске то же, что после GNU tar, время до миллиардной доли секунды? real_again.sh ПАПКА_ИТОГА
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; RUN=experiments/2026-12-31_ONION-17/run; W=$(mktemp -d); mkdir "$W/arc"
cp gha_out/onion17_real/list.json "$OUT/list.json"
python3 "$RUN/real_fetch.py" gha_out/onion17_edges/edges.json "$W/arc" "$OUT/list.json" | tee "$OUT/list.txt"
cp -r onion/targz "$W/targz"
bash "$RUN/box.sh" real_again_box.sh "$W" | tee "$OUT/real.txt"
