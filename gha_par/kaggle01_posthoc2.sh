#!/bin/bash
# KAGGLE-01, пост-хок после вердикта: по совету 53: K4 + 0,05 и соревнование 7559 (kg_posthoc2.py) — в копии каталога, вывод только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-29_KAGGLE-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
{ echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/kaggle_test/test_results.json $E/kg_verdicts.py $E/kg_posthoc2.py; } | tee "$OUT/machine.txt"
W=$(mktemp -d); cp -r "$E/." "$W/"; cd "$W"
python3 kg_posthoc2.py kaggle_test/test_results.json "$OUT/posthoc2.json" > "$OUT/posthoc2.log" 2>&1 && c=0 || c=$?; echo "kg_posthoc2.py: код $c" | tee "$OUT/steps.txt"
