#!/bin/bash
# MATMUL, пилот (KIDLAB-01, 14.12.2026): умножение матриц мозгом размера малыша (GRU H 90), одна задача на сеть — строка на столбец (dot),
# матрицы 2×2 (mat2) и 3×3 (mat3), ответ по модулю 10. Слова автора, 14.12.2026: «Хм а попробуй научить его матрицы перемножать.
# Сколько движений он делает для ответа?» 300 000 шагов — чтобы видеть плато (урок ERRORS № 398); кривая раз в 30 000 шагов.
# Сиды 98–99 в тест не входят. Сначала — правда вторым способом (kid/test_matmul.py). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_matmul.py
python3 kid/matmul.py "$OUT" --tasks mat3,dot,mat2 --steps 300000 --seeds 98-99 --par 4
python3 kid/matmul.py "$OUT" --summary
python3 - "$OUT" <<'PY'
import json, glob, os, sys
for p in sorted(glob.glob(os.path.join(sys.argv[1], "*_s*.json"))):
    r = json.load(open(p)); k = "acc" if r["k"] else "acc10"
    print(f"{r['task']} сид {r['seed']}: кривая {k} по 30 000 шагов: " + " ".join(f"{c[k]:.3f}" for c in r["curve"]) +
          (f"; по запросам {[round(x, 3) for x in r['final']['by_query']]}" if r["k"] else f"; длины 5/7/13 в конце {r['final']['acc5']:.3f}/{r['final']['acc7']:.3f}/{r['final']['acc13']:.3f}"))
PY
