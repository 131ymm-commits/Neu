#!/bin/bash
# SOCIAL-01 (повтор первой волны SOCIAL как тест на сидах 100–111; слова автора 14.12.2026: «Может какие то механизмы социального взаимодействия моделей маленького Ноя между собой позволят создавать новые слои ЛЛМ? Тоесть посмотрим может появится новый социальный уровень?»).
# Мощность по разбросу первой волны (сиды 0–11): H1 talk10 − cut10, H2 talk10 − он же с чужой речью, H3 shuffle10 − cut10 (неспецифичность), H4 solo − talk10;
# α = 0,05/4 на гипотезу (одностороннее), 12 сидов, оценка Монте-Карло (kid/social_power.py). Числа для предрегистрации — из этого лога.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/social_power.py --selftest | tee "$OUT/selftest.txt"
python3 kid/social_power.py gha_out/ksoc_talk10 gha_out/ksoc_cut10 gha_out/ksoc_shuffle10 gha_out/ksoc_solo --json "$OUT/power.json" | tee "$OUT/power.txt"
