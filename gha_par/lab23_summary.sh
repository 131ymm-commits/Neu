#!/bin/bash
# Сводки KIDLAB-01 волн 2 и 3 (разведка). Волна 3 сравнивается с lab2_full (тот же код, без утечки любопытства).
set -euo pipefail
OUT="$1"
pip install -q numpy
T=$(mktemp -d); for d in gha_out/lab3_*; do ln -s "$PWD/$d" "$T/$(basename $d)"; done; ln -s "$PWD/gha_out/lab2_full" "$T/lab3_full"
cd kid
python3 lab_summary.py ../gha_out "../$OUT/summary2.json" lab2_ | tee "../$OUT/summary2.txt"
python3 lab_summary.py "$T" "../$OUT/summary3.json" lab3_ | tee "../$OUT/summary3.txt"
