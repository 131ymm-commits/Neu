#!/bin/bash
# DISTILL-05 «ТОКЕН-ОПЕРАТОРЫ»: повтор разбора пилота 3 (до регистрации) после повтора 2 цикла критики: Δ1* = s1 − s10 на слое, состав контраста, мощность от SESOI, ожидания с хешами кода (правило «Пилот и мощность», 29.11.2026). Файл создан make_jobs_d5.py (процессор раннера, без ключей).
set -euo pipefail
OUT="$1"
E=experiments/2026-11-25_DISTILL-05
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_PROGRESS_BARS=1 TOKENIZERS_PARALLELISM=false
OUT=$(realpath "$OUT")
trap 'rm -rf "$OUT"/p_*' EXIT                  # повтор 2 критика, Ж3: сборка сырых ответов не уходит в коммит и при сбое
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import numpy, scipy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__)" | tee "$OUT/versions.txt"
python3 tools/test_raw_status.py | tee "$OUT/raw_status_test.log" | tail -1
python3 $E/test_scales_d5.py > "$OUT/tests.log" 2>&1 || true
grep -E "^✗|провалов" "$OUT/tests.log" | tail -3
grep -q "провалов: 0" "$OUT/tests.log"
python3 $E/distill05_extract.py merge "$OUT/p_T_7" pilot7 thousands gha_out/distill05_p3_*
cat > "$OUT/spec1.json" <<SPEC
{"sets": {"pilot7": ["$OUT/p_T_7"]}, "B": 400}
SPEC
python3 $E/scales_d5.py pilot "$OUT/pilot1.json" "$OUT/spec1.json" > "$OUT/pilot1.log" 2>&1     # проход 1: состав контраста
CSET=$(python3 $E/prereg_numbers_d5.py --cset "$OUT/pilot1.json")
echo "состав контраста: $CSET"
cat > "$OUT/spec.json" <<SPEC
{"sets": {"pilot7": ["$OUT/p_T_7"]}, "B": 400, "cset": $CSET}
SPEC
python3 $E/scales_d5.py pilot "$OUT/pilot.json" "$OUT/spec.json" > "$OUT/pilot.log" 2>&1        # проход 2: контраст с постоянным составом
tail -3 "$OUT/pilot.log"
rm -f "$OUT/expect_d5.json"                       # повтор 2 критика, Н3: старые ожидания не переживают повтор разбора
python3 $E/prereg_numbers_d5.py --pilot3 "$OUT/pilot.json" --write "$OUT/expect_d5.json" > "$OUT/prereg_numbers.log" 2>&1 || true   # замок констант сверяется при регистрации
[ -s "$OUT/expect_d5.json" ] || { tail -20 "$OUT/prereg_numbers.log"; echo "СТОП: разбор пилота 3 не дописал ожидания"; exit 1; }
grep -E "^## |решающее|описательно" "$OUT/prereg_numbers.log" || true
