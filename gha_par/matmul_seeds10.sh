#!/bin/bash
# MATMUL, разведка на 10 сидах (KIDLAB-01, 14.12.2026): строка на столбец (dot) и матрицы 2×2 (mat2), 300 000 шагов, сиды 10–19 —
# доля решённых и форма кривой по 10 сидам (правило CLAUDE.md «Пилот и мощность»: по двум сидам пилота форму не выводить).
# Пилот (сиды 98–99, gha_out/matmul_pilot): dot и mat2 решены у обоих, mat3 — 0,27 при угадывании 0,12. Ожидания — docs/2026-12-14_matmul.md. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_matmul.py
python3 kid/matmul.py "$OUT" --tasks mat2,dot --steps 300000 --seeds 10-19 --par 4
python3 kid/matmul.py "$OUT" --summary
python3 - "$OUT" <<'PY'
import json, glob, os, sys
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*_s*.json"))):
    r = json.load(open(p)); k = "acc" if r["k"] else "acc10"
    print(f"{r['task']} сид {r['seed']}: кривая {k} по 30 000 шагов: " + " ".join(f"{c[k]:.3f}" for c in r["curve"]) +
          (f"; по запросам {[round(x, 3) for x in r['final']['by_query']]}" if r["k"] else f"; длины 5/7/13/20 в конце {r['final']['acc5']:.3f}/{r['final']['acc7']:.3f}/{r['final']['acc13']:.3f}/{r['final']['acc20']:.3f}"))
PY
