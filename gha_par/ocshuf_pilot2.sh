#!/bin/bash
# OCSHUF-01: перезамер пилота на исправленном коде (совет 84) — D₇ на пилотных ответах OCCOR-01 (в тест не входят), R = 20,
# B = 200, замер времени; затем числа PREREG (мощность, ожидания, вес, выбор R по времени). Порог D_agree +0,08 и правило выбора
# R записаны в коде до перезамера. Сначала тесты на заглушках (0 провалов, иначе СТОП). Процессор раннера, без ключей.
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-30_OCSHUF-01
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
echo "ядер: $(nproc)" | tee -a "$OUT/versions.txt"
python3 $E/test_ocshuf.py > "$OUT/tests.log" 2>&1 || true
tail -1 "$OUT/tests.log"
grep -q "^провалов: 0 " "$OUT/tests.log" || { echo "СТОП: тесты не прошли"; exit 1; }
python3 $E/ocshuf.py experiments/2026-11-14_OCCOR-01/pilot/out "$OUT/pilot.json" --B 200 --R 20 --workers "$(nproc)" | tee "$OUT/pilot.log"
cd $E && python3 prereg_numbers_ocshuf.py "$OUT/pilot.json" ../2026-11-14_OCCOR-01/run/out ../2026-11-14_OCMIX-01/run/out "$OUT/numbers.json" | tee "$OUT/prereg_numbers.log"
