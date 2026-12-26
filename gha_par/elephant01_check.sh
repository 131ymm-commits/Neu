#!/bin/bash
# ELEPHANT-01: проверки кода на раннере GitHub Actions, без голов и без ключа: тесты, вторая проверка правды чтением текста, свойства мира,
# сухой прогон всей цепочки на заглушках. Место счёта — по правилу автора 15.11 и 29.11.2026.
set -euo pipefail
OUT="$(realpath "$1")"
cd experiments/2026-12-25_ELEPHANT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
{ python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"; sha256sum *.py; echo "начало $(date -u +%H:%M:%S)"; } | tee "$OUT/versions.txt"
python3 test_elephant.py > "$OUT/tests.txt" 2>&1 && echo "тесты: код 0" | tee -a "$OUT/steps.txt" || { echo "тесты: СБОЙ" | tee -a "$OUT/steps.txt"; exit 1; }
# правда вторым способом: четыре размера, независимые части — параллельно
python3 elephant_check.py --seeds 1-1500 --fills 1 --world '{"per_site": 10}' > "$OUT/truth_s10.txt" 2>&1 &
python3 elephant_check.py --seeds 1-1500 --fills 1 --world '{"per_site": 20}' > "$OUT/truth_s20.txt" 2>&1 &
python3 elephant_check.py --seeds 1-150 --fills 20 --world '{"per_site": 10}' > "$OUT/truth_l10.txt" 2>&1 &
python3 elephant_check.py --seeds 1-60 --fills 80 --world '{"per_site": 10}' > "$OUT/truth_xl10.txt" 2>&1 &
fail=0; for p in $(jobs -p); do wait "$p" || fail=1; done
cat "$OUT"/truth_*.txt; echo "правда вторым способом: сбоев $fail" | tee -a "$OUT/steps.txt"
for ps in 10 20; do python3 elephant_world.py stats --seeds 1-1000 --per-site $ps > "$OUT/world_ps$ps.json"; done
echo "конец $(date -u +%H:%M:%S)" | tee -a "$OUT/versions.txt"
exit $fail
