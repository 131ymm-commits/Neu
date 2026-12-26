#!/bin/bash
# ELEPHANT-01: цепочка анализа. Одна и та же для сухого прогона на пилоте и для теста. Без голов и без ключа; место счёта — раннер GitHub Actions.
#   bash analyze_job.sh ПАПКА_ВЫВОДА CONFIG.json ПАПКА_ОТВЕТОВ [ФАЙЛ_СУММ]
# Порядок: суммы sha256 зарегистрированных файлов (расхождение — стоп) → тесты кода и правда вторым способом на всех задачах (сбой — стоп) →
# анализ → пересчёт другим кодом. Коды шагов — в steps.txt.
set -euo pipefail
OUT="$(realpath "$1")"; CFG="$2"; RUNS="$3"; SUMS="${4:-}"
cd "$(dirname "$(realpath "$0")")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
{ python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"; echo "начало $(date -u +%H:%M:%S)"; sha256sum ./*.py ./*.sh "$CFG" "$RUNS"/calls.jsonl*; } | tee "$OUT/versions.txt"
: > "$OUT/steps.txt"
step() { local n="$1" t0 c; shift; t0=$(date +%s); "$@" > "$OUT/$n.txt" 2>&1 && c=0 || c=$?; echo "$n: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"; return "$c"; }
if [ -n "$SUMS" ]; then step sums sha256sum -c "$SUMS"; fi
step tests python3 test_elephant.py & a=$!
step truth python3 elephant_check.py --config "$CFG" & b=$!
wait "$a"; wait "$b"
step analysis python3 elephant_analyze.py --config "$CFG" --runs "$RUNS" --out "$OUT/results.json"
step recheck python3 recheck.py --config "$CFG" --runs "$RUNS" --analysis "$OUT/results.json"
cat "$OUT/analysis.txt" "$OUT/recheck.txt"
echo "конец $(date -u +%H:%M:%S)" | tee -a "$OUT/versions.txt"
