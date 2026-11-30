#!/bin/bash
# OCSHUF-01: числа PREREG на раннере — разброс по перестановкам (50 на пилоте), ошибка D на двух тестах, мощность при SESOI,
# ожидания и вес. Перед этим — тесты на заглушках (0 провалов, иначе СТОП). Тестовые данные читаются только для числа задач.
# Процессор раннера, без ключей.
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-30_OCSHUF-01
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
python3 $E/test_ocshuf.py | tee "$OUT/tests.log" | tail -1
grep -q "^провалов: 0 " "$OUT/tests.log" || { echo "СТОП: тесты не прошли"; exit 1; }
python3 $E/prereg_numbers_ocshuf.py experiments/2026-11-14_OCCOR-01/pilot/out experiments/2026-11-14_OCCOR-01/run/out \
  experiments/2026-11-14_OCMIX-01/run/out "$OUT/numbers.json" --R 50 --RB 20 | tee "$OUT/prereg_numbers.log"
