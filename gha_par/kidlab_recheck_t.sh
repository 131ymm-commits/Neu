#!/bin/bash
# ERRORS № 402: пересчёт прошлых сравнений KIDLAB с парным t-интервалом (ddof 1, t₀.₉₇₅; kid/tstat.py) рядом с прежним интервалом бутстрепа.
# Волны 5–12 — те же задания сравнения (gha_par/lab*_compare.sh) в новую папку; MODLAB-2…5 — сводки kid/modlab.py по копиям прогонов.
# Смены решения «не задевает 0» перечисляет kid/recheck_t.py. Прежние вердикты ожиданий не меняются (пост-хок). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
python3 kid/tstat.py
for n in lab567 lab8 lab910 lab11 lab12; do
  mkdir -p "$OUT/$n"; bash "gha_par/${n}_compare.sh" "$OUT/$n" > "$OUT/$n/log.txt" 2>&1 || echo "сбой сравнения $n (лог в $OUT/$n/log.txt)"
done
W=$(mktemp -d); mkdir -p "$OUT/modlab"
for d in gha_out/modlab2_m101 gha_out/modlab2_m11 gha_out/modlab2_m13 gha_out/modlab2_m37 gha_out/modlab2_m41 gha_out/modlab2_m7 gha_out/modlab2_pilot \
         gha_out/modlab3_count gha_out/modlab3_pilot gha_out/modlab4_clock gha_out/modlab4_count gha_out/modlab4_order gha_out/modlab4_pilot/count gha_out/modlab5_sum; do
  n=$(echo "$d" | sed 's|gha_out/||; s|/|_|g'); mkdir -p "$W/$n"
  cp $d/m*_s*.json "$W/$n/" 2>/dev/null || true; cp $d/count*_s*.json "$W/$n/" 2>/dev/null || true
  if python3 kid/modlab.py "$W/$n" --summary > "$OUT/modlab/$n.txt" 2>&1; then cp "$W/$n/summary.json" "$OUT/modlab/$n.json"; else echo "сбой сводки $n"; tail -2 "$OUT/modlab/$n.txt"; fi
done
python3 kid/recheck_t.py "$OUT/recheck.json" "$OUT" | tee "$OUT/recheck.txt"
