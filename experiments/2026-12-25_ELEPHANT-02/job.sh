#!/bin/bash
# ELEPHANT-02: одна цепочка для пилота, проверки и теста. Без голов и без ключа; место счёта — раннер GitHub Actions.
#   bash job.sh ПАПКА_ВЫВОДА ПАПКА_ОТВЕТОВ ЗЁРНА [ФАЙЛ_СУММ] [power]
# Порядок: суммы sha256 зарегистрированных файлов (расхождение — стоп) → тесты кода, фразы и правда задач вторым способом (сбой — стоп) → анализ →
# пересчёт другим кодом → мощность, если просили. Коды шагов — в steps.txt.
set -euo pipefail
OUT="$(realpath "$1")"; RUNS="$2"; SEEDS="$3"; SUMS="${4:-}"; POWER="${5:-}"
cd "$(dirname "$(realpath "$0")")"
E1=../2026-12-25_ELEPHANT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
{ python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"; echo "начало $(date -u +%H:%M:%S)"; sha256sum ./*.py ./*.sh ./config.json "$RUNS"/calls.jsonl*; } | tee "$OUT/versions.txt"
: > "$OUT/steps.txt"
step() { local n="$1" t0 c; shift; t0=$(date +%s); "$@" > "$OUT/$n.txt" 2>&1 && c=0 || c=$?; echo "$n: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"; return "$c"; }
if [ -n "$SUMS" ]; then step sums sha256sum -c "$SUMS"; fi
step tests python3 test_e2.py & a=$!
step phrases python3 e2_prompts.py truth --seeds "$SEEDS,1-600" & b=$!
step truth python3 $E1/elephant_check.py --seeds "$SEEDS,1-600" --world '{"per_site": 20, "margin": [5, 40]}' & c=$!
wait "$a"; wait "$b"; wait "$c"
step analysis python3 e2_analyze.py --runs "$RUNS" --seeds "$SEEDS" --out "$OUT/results.json"
step recheck python3 e2_recheck.py --runs "$RUNS" --seeds "$SEEDS" --analysis "$OUT/results.json"
if [ -n "$POWER" ]; then step power python3 e2_power.py --pilot "$OUT/results.json" --n 60 --reps 4000 --out "$OUT/power.json"; fi
cat "$OUT/analysis.txt" "$OUT/recheck.txt"
echo "конец $(date -u +%H:%M:%S)" | tee -a "$OUT/versions.txt"
