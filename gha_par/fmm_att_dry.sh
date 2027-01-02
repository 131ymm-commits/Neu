#!/bin/bash
# FMM-01, попытка: сухой прогон всей цепочки до регистрации (17.12.2026; слова автора: «хм умножение больших матриц. давай пробовать»).
# Все 12 частей заданий (A 2, B 2, C 4, D 2, E 2) в сухом режиме: сиды +90 000, бюджет 2·10⁵ — затем вердикт по их json.
# Ожидание: правда цела во всех частях; вердикт — «нет данных» по Т1–Т3 с причинами «сухая часть» и «набор сидов не совпал»
# (так и задумано: сухие части в тест не идут). Самопроверки — те же, что в заданиях. Ключ API не нужен и снимается.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; E=experiments/2026-12-15_FMM-01
pip install -q numpy==2.5.3
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "gcc $(gcc -dumpfullversion)"; python3 --version; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
for t in fmm/test_escape.py fmm/test_escape_r4.py "$E/test_attempt_verdict.py"; do python3 "$t" > "$OUT/$(basename "$t" .py).txt" 2>&1; tail -1 "$OUT/$(basename "$t" .py).txt"; done
python3 fmm/test_fmm_c.py --b > "$OUT/test_fmm_c.txt" 2>&1; tail -1 "$OUT/test_fmm_c.txt"
for bk in A:2 B:2 C:4 D:2 E:2; do
  b=${bk%%:*}; k=${bk##*:}
  for j in $(seq 0 $((k - 1))); do
    python3 "$E/attempt.py" "$b" "$j" "$k" "$OUT/parts" --workers 4 --dry
  done
done
rm -rf "$OUT"/parts/att_*_*/
python3 -I -c "
import json, glob, sys
for f in sorted(glob.glob(sys.argv[1] + '/att_*_*.json')):
    d = json.load(open(f)); r = d['records']
    print(f.split('/')[-1], 'dry', d['dry'], 'сиды', d['seeds'], 'итерации', [x['iters'] for x in r], 'лучший', [x['best'] for x in r], 'правда', d['summary']['truth'])
" "$OUT/parts" | tee "$OUT/parts.txt"
python3 "$E/attempt_verdict.py" "$OUT/parts" --out "$OUT/verdict_dry.json" | tee "$OUT/verdict_dry.txt"
