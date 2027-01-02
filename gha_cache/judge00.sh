#!/bin/bash
# начало: пусто
# частей: 1
# JUDGE-00 (02.01.2027): бесплатный пересчёт архивов по experiments/2027-01-02_JUDGE-00/PLAN.md. Без секретов, сети и вызовов голов.
set -euo pipefail
out=$1; c=experiments/2027-01-02_JUDGE-00/judge00.py
python3 -m pip install -q numpy scipy 2>&1 | tail -1 || true
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
{ date -u; git log -1 --format=%H -- experiments/2027-01-02_JUDGE-00; sha256sum "$c" experiments/2027-01-02_JUDGE-00/PLAN.md; python3 -c 'import sys,numpy;print(sys.version.split()[0],numpy.__version__)'; nproc; } | tee "$out/where.txt"
python3 "$c" selftest | tee "$out/selftest.txt"
python3 "$c" curve "$out/curve.json" & p=$!
python3 "$c" rows "$out/rows.json"
wait $p
python3 "$c" show "$out" | tee "$out/show.txt"
