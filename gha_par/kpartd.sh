#!/bin/bash
# SOCIAL-3, сухой прогон цепочки ревизии после проверки кода (15.12.2026; слова автора: «Да, начинай опыт с партнёром»; вопрос — «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму»).
# Сиды 12–14 (вне 0–11), короткие шаги: детство 3 000, уроки 4 000, проверка каждые 1 000; все 14 ветвей сида — в одном задании (run_seed), по 4 одновременно.
# Плюс: потолок по информации в полном размере (S = 300; от обучения не зависит), мощность по архиву лестницы SOCIAL-2, сводка полного пилота (сид 12, ревизия 3ab1f2d9) — отпечатки детства, точка 0, сверка с архивом.
# Зачем: цепочка partner.py all → partner_ceiling.py → partner_read.py до регистрации; время проверки с R = 16 масками; числа мощности для регистрации — из этого лога.
set -euo pipefail
OUT="$(realpath "$1")"; export OUT
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/test_partner.py | tee "$OUT/test_partner.txt"
python3 kid/test_social.py | tee "$OUT/test_social.txt"
python3 kid/partner_ceiling.py --selftest | tee "$OUT/ceiling_selftest.txt"
python3 kid/partner_read.py --selftest | tee "$OUT/read_selftest.txt"
python3 kid/partner_power.py --selftest | tee "$OUT/power_selftest.txt"
python3 kid/partner_power.py gha_out/klev_sum/levels_sum.json | tee "$OUT/power.txt"
python3 kid/partner_pilot.py gha_out/kpartp_1 gha_out/kpartp_2 gha_out/kpartp_3 gha_out/kpartp_4 | sed -n '/Проверки цепочки/,$p' | tee "$OUT/pilot_checks.txt"
export LAB_PAR=4 SOC_EVERY=1000
mkdir -p "$OUT/runs"
{ time python3 kid/partner.py all 12 14 "$OUT/runs" 3000 4000; } > "$OUT/runs.log" 2>&1
python3 kid/partner_pilot.py "$OUT/runs" | tee "$OUT/dry_pilot.txt"
{ time python3 kid/partner_ceiling.py "$OUT/ceiling.json" 300; } > "$OUT/ceiling.txt" 2>&1
cat "$OUT/ceiling.txt"
python3 kid/partner_read.py "$OUT/runs" --seeds 12,13,14 --final 4000 --early 1000 --ceiling "$OUT/ceiling.json" --json "$OUT/read.json" | tee "$OUT/read.txt"
