#!/bin/bash
# OCSHUF-01 «ПЕРЕМЕШАННЫЕ-ПАРЫ»: тест П1 — D на тестовых ответах OCCOR-01 (PREREG-OCSHUF-01.md). Сверка хешей регистрации, тесты
# на заглушках (0 провалов, иначе СТОП), разбор: B = 4000, R = 20 перестановок в точке и в каждом повторе (свежие), интервал M4; повторы пишутся частями с продолжением. Шаблон лежит в
# jobs/: пуш регистрации ничего не запускает. Процессор раннера, без ключей.
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-30_OCSHUF-01
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
python3 $E/prereg_hashes_ocshuf.py --verify | tee "$OUT/hashes.log"
python3 $E/test_ocshuf.py | tee "$OUT/tests.log" | tail -1
grep -q "^провалов: 0 " "$OUT/tests.log" || { echo "СТОП: тесты не прошли"; exit 1; }
python3 $E/ocshuf.py experiments/2026-11-14_OCCOR-01/run/out "$OUT/test.json" --B 4000 --R 20 --workers "$(nproc)" --reps "$OUT/reps.jsonl" | tee "$OUT/test.log"
