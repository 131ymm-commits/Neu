#!/bin/bash
# SOCIAL, сводка первой волны (14.12.2026): 6 ветвей и те контроли, что уже готовы (полная сводка с тремя контролями — ksoc_sum2) × сиды 0–11 из gha_out/ksoc_*; ожидания S1–S10 — коммит 34cb2089, S11–S12 — 52bc49f1 (до запуска).
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/social_read.py --selftest | tee "$OUT/selftest.txt"
D=""; for a in talk10 clone10 talk2 cut10 shuffle10 solo cutq10 cut10_mi shuffle10_mi; do [ -d "gha_out/ksoc_$a" ] && D="$D gha_out/ksoc_$a"; done
echo "папки:$D" | tee "$OUT/dirs.txt"
python3 kid/social_read.py $D --json "$OUT/social_sum.json" | tee "$OUT/summary.txt"
