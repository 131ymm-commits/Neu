#!/bin/bash
# Скачать на раннере архивы, которые люди раздают, и внутри коробки, без сети, спросить на них исправную программу и порчи без свидетелей. real.sh ПАПКА_ИТОГА
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; RUN=experiments/2026-12-31_ONION-17/run; W=$(mktemp -d); mkdir "$W/arc"
python3 "$RUN/real_fetch.py" gha_out/onion17_edges/edges.json "$W/arc" "$OUT/list.json" | tee "$OUT/list.txt"
cp -r onion/targz "$W/targz"; cat gha_out/onion17_mutants_*/mutants.jsonl > "$W/mutants.jsonl"; cp gha_out/onion17_analyze/result.json "$W/"
bash "$RUN/box.sh" real_box.sh "$W" | tee "$OUT/real.txt"
cp "$W/real.json" "$OUT/"
