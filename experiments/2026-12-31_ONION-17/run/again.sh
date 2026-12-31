#!/bin/bash
# Повтор порч на раннере: again.sh ПАПКА_ИТОГА ЧАСТЬ ВСЕГО
# Спорные архивы сверяются снаружи коробки: внутри неё GNU tar 1.34, а обещания сверены с 1.35 — такая стоит на самом раннере.
# Итоги копируются, даже если что-то не сошлось.
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; RUN=experiments/2026-12-31_ONION-17/run
W=$(mktemp -d); mkdir "$W/out"
cp -r onion/targz "$W/targz"
ended=0
bash $RUN/box.sh again_box.sh "$W" "$2" "$3" || ended=$?
if [ -f "$W/out/again.jsonl" ]; then cp "$W/out/again.jsonl" "$OUT/"; fi
python3 $RUN/odd.py "$W/out/targz" 10000 $(($2 * 1000000)) | tee "$OUT/odd.txt" || ended=$?
exit $ended
