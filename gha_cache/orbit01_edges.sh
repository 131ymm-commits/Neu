#!/bin/bash
# начало: пусто
# частей: 1
# ORBIT-01, пост-хок по решению совета 89: края интервала K6, смена исхода одного прогона, второй способ интервала, мутант границы.
# Закрытие линии по словам автора 02.01.2027: «Если да, аккуратно закрываем сторонние ветки, вводим в проект то что уже найдено и снова в основу.»
# Вердиктов опыта не меняет. Вход — готовые разборы gha_out/orbit01_test_an/.
set -euo pipefail
out=$PWD/$1; A=$PWD/gha_out/orbit01_test_an; cd experiments/2026-12-07_ORBIT-01
{ date -u; python3 --version; grep -m1 'model name' /proc/cpuinfo; sha256sum posthoc_edges.py analyze_orbit.py "$A"/test.json "$A"/test_Tm50.json "$A"/test_Tp50.json "$A"/sens_drop100000.json; } > "$out/machine.txt"
python3 make_frozen.py frozen.json --check > "$out/frozen_check.txt"
python3 posthoc_edges.py "$A/test.json" "$A/test_Tm50.json" "$A/test_Tp50.json" "$A/sens_drop100000.json" "$out/edges.json" | tee "$out/edges.txt"
