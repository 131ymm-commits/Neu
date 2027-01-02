#!/bin/bash
# MATMUL, второй пилот mat3 (KIDLAB-01, 14.12.2026): матрицы 3×3 при обучении 1 000 000 шагов (втрое дольше пилота) — плато 0,27 из пилота
# держится или ломается (у mat2 сида 98 плато 0,51 держалось 60–120 тыс. шагов и сменилось на 1,0). Тот же мозг, H 90; кривая раз в 100 000 шагов.
# Сиды 98–99, как в пилоте: те же начала и числа обучения, сравнение по шагам. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_matmul.py
python3 kid/matmul.py "$OUT" --tasks mat3 --steps 1000000 --seeds 98-99 --par 2
python3 kid/matmul.py "$OUT" --summary
python3 - "$OUT" <<'PY'
import json, glob, os, sys
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*_s*.json"))):
    r = json.load(open(p)); k = "acc" if r["k"] else "acc10"
    print(f"{r['task']} сид {r['seed']}: кривая {k} по 100 000 шагов: " + " ".join(f"{c[k]:.3f}" for c in r["curve"]) +
          (f"; по запросам {[round(x, 3) for x in r['final']['by_query']]}" if r["k"] else f"; длины 5/7/13/20 в конце {r['final']['acc5']:.3f}/{r['final']['acc7']:.3f}/{r['final']['acc13']:.3f}/{r['final']['acc20']:.3f}"))
PY
