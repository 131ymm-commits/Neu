#!/bin/bash
# ELEPHANT-01: сухой прогон цепочки анализа на ответах пилота 2 и расчёт мощности — на раннере GitHub Actions, без голов и без ключа.
# Прогон 3 (25.12.2026): после заседания 97 — защита метки самообмана, счёт по базовой ставке, копии 2–4 сняты.
# Прогон 4: миры мощности «0,25», «0,15» и «наоборот» — с самообманом у худшей ветви (ERRORS № 478, п. 5).
# Головы вызваны через CLI из сессии, их ответы — pilot/calls.jsonl.gz. Цепочка та же, что пойдёт на тесте (analyze_job.sh).
set -euo pipefail
OUT="$(realpath "$1")"
E="$(realpath experiments/2026-12-25_ELEPHANT-01)"
bash "$E/analyze_job.sh" "$OUT" config_pilot.json pilot
cd "$E"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
# миры для мощности: файл в репозитории обязан совпасть с пересчитанным здесь из ответов пилота
python3 make_scenarios.py --pilot "$OUT/results.json" --config config_test.json --out "$OUT/scenarios.json" > "$OUT/scenarios.txt"
python3 elephant_world.py cuts --seeds 1-500 > "$OUT/cuts.txt"
cmp "$OUT/scenarios.json" scenarios.json && echo "миры: совпали с репозиторием" | tee -a "$OUT/steps.txt"
for s in $(python3 -c "import json; print(' '.join(json.load(open('scenarios.json'))))"); do
  python3 elephant_power.py --config config_test.json --scenarios scenarios.json --only "$s" --reps 4000 --out "$OUT/power_$s.json" > "$OUT/power_$s.txt" 2>&1 &
done
fail=0; for p in $(jobs -p); do wait "$p" || fail=1; done
cat "$OUT"/power_*.txt; echo "мощность: сбоев $fail" | tee -a "$OUT/steps.txt"
sha256sum config_test.json scenarios.json >> "$OUT/versions.txt"
exit "$fail"
