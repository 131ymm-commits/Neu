#!/bin/bash
# OCSHUF-01 «ПЕРЕМЕШАННЫЕ-ПАРЫ»: пилот — D = ИОИ(LR-SHUF) − ИОИ(LR-AGREE) на пилотных ответах OCCOR-01 (в тест не входят).
# Сначала тесты на заглушках (0 провалов, иначе СТОП); затем разбор с B = 1000 повторов бутстрепа для оценки разброса D.
# Процессор раннера, без ключей.
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-30_OCSHUF-01
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
python3 $E/test_ocshuf.py | tee "$OUT/tests.log" | tail -1
grep -q "^провалов: 0 " "$OUT/tests.log" || { echo "СТОП: тесты не прошли"; exit 1; }
python3 $E/ocshuf.py experiments/2026-11-14_OCCOR-01/pilot/out "$OUT/pilot.json" --B 1000 --R 5 --workers "$(nproc)" | tee "$OUT/pilot.log"
