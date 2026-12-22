#!/bin/bash
# SOCIAL-01 (повтор первой волны SOCIAL как тест на сидах 100–111; слова автора 14.12.2026: «Может какие то механизмы социального взаимодействия моделей маленького Ноя между собой позволят создавать новые слои ЛЛМ? Тоесть посмотрим может появится новый социальный уровень?»).
# Мощность после проверки по трём линзам: 5 гипотез (H1, H1b — синергия на 10 цифрах, H2, H3, H4), α = 0,05/5; разбивка по 8 задачам (H1, H1b);
# вред ложной речи к H2 (talk10 in_shuf − cut10). Разброс — первая волна (сиды 0–11). Числа для предрегистрации — из этого лога.
# Плюс на раннере: проверки кода kid/test_social.py (с git-историей, проверка 8), самопроверки вердикта и мощности, мутанты кода вердикта (kid/social01_mutants.py).
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/test_social.py | tee "$OUT/test_social.txt"
python3 kid/social01_test.py --selftest | tee "$OUT/selftest_verdict.txt"
python3 kid/social01_mutants.py | tee "$OUT/mutants_verdict.txt"
python3 kid/social_power.py --selftest | tee "$OUT/selftest_power.txt"
python3 kid/social_power.py gha_out/ksoc_talk10 gha_out/ksoc_cut10 gha_out/ksoc_shuffle10 gha_out/ksoc_solo --json "$OUT/power.json" | tee "$OUT/power.txt"
