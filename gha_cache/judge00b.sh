#!/bin/bash
# начало: пусто
# частей: 1
# JUDGE-00, пост-хок. План — experiments/2027-01-02_JUDGE-00/POSTHOC.md (коммит до этого задания). Денег нет.
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
OUT="$1"; mkdir -p "$OUT"; D=experiments/2027-01-02_JUDGE-00
{ date -u; git rev-parse HEAD; sha256sum $D/judge00b.py $D/judge00.py $D/POSTHOC.md; } > "$OUT/where.txt"
python3 -m pip install --quiet 'numpy==2.6.0'
python3 -c 'import sys, numpy; print(sys.version.split()[0], numpy.__version__)' >> "$OUT/where.txt"
python3 -B $D/judge00b.py selftest > "$OUT/selftest.txt"
python3 -B $D/judge00b.py run "$OUT/posthoc.json"
python3 -B $D/judge00b.py show "$OUT/posthoc.json" | tee "$OUT/show.txt"
