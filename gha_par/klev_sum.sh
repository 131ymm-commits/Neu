#!/bin/bash
# SOCIAL-2 — сводка лестницы уровней (14.12.2026): 48 заданий klev_* (сиды 0–11, 300 000 шагов); ожидания L1–L10 — коммит 4e1b7c34, L11–L16 — ccf256cc (до запуска).
# L10 и L15 сверяются с первой волной (gha_out/ksoc_talk10, ksoc_solo, ksoc_cut10, ksoc_clone10).
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/levels_read.py --selftest | tee "$OUT/selftest.txt"
D=$(ls -d gha_out/klev_* | grep -v -e '/klevp_' -e '/klev_sum' | tr '\n' ' ')
echo "папки: $D" | tee "$OUT/dirs.txt"
python3 kid/levels_read.py $D --wave1 gha_out --json "$OUT/levels_sum.json" | tee "$OUT/summary.txt"
