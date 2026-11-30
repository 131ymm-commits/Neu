#!/bin/bash
# DISTILL-05, совет 83 (после теста): вес C-112 при фактическом числе сред теста (19 из ожидаемых 22) и проверка направленного слова
# PREREG §11 «при меньшем числе сред вес меньше» на сетке m = 16 … 24. Та же функция мощности и зерно, что в разборе пилота 3
# (prereg_numbers_d5.power_at). Код опыта не меняется. Процессор раннера, без ключей.
set -euo pipefail
OUT=$(realpath "$1")
E=experiments/2026-11-25_DISTILL-05
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__)" | tee "$OUT/versions.txt"
python3 $E/prereg_hashes_d5.py --verify | tee "$OUT/hashes.log"
python3 $E/weight_m_d5.py "$OUT" | tee "$OUT/weight_m.log"
