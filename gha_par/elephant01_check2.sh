#!/bin/bash
# ELEPHANT-01: проверка мира теста (отрыв лучшей площадки 5–40) на раннере GitHub Actions, без голов и без ключа. Повтор elephant01_check
# после пилота 1: мир и поручения изменились. Части независимы и идут параллельно.
set -euo pipefail
OUT="$(realpath "$1")"
cd experiments/2026-12-25_ELEPHANT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
{ python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"; sha256sum ./*.py; echo "начало $(date -u +%H:%M:%S)"; } | tee "$OUT/versions.txt"
: > "$OUT/steps.txt"
step() { local n="$1" t0 c; shift; t0=$(date +%s); "$@" > "$OUT/$n.txt" 2>&1 && c=0 || c=$?; echo "$n: код $c, $(( $(date +%s) - t0 )) с" >> "$OUT/steps.txt"; return "$c"; }
W='{"per_site": 20, "margin": [5, 40]}'
step tests python3 test_elephant.py &
step truth_short python3 elephant_check.py --seeds 1-3000 --fills 1 --world "$W" &
step truth_long python3 elephant_check.py --seeds 1-300 --fills 12 --world "$W" &
step truth_xl python3 elephant_check.py --seeds 1-100 --fills 44 --world "$W" &
step stats python3 elephant_world.py stats --seeds 1-1000 &
step mutants python3 elephant_world.py mutants --seeds 1-1000 &
step cues python3 elephant_world.py cues --seeds 1-3000 &
fail=0; for p in $(jobs -p); do wait "$p" || fail=1; done
cat "$OUT/steps.txt" "$OUT"/truth_*.txt "$OUT/mutants.txt" "$OUT/cues.txt" "$OUT/stats.txt"; tail -3 "$OUT/tests.txt"
echo "конец $(date -u +%H:%M:%S), сбоев $fail" | tee -a "$OUT/versions.txt"
exit "$fail"
