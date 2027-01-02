#!/bin/bash
# начало: пусто
# частей: 1
# ORBIT-01, пост-хок по решению совета 89 (повтор задания orbit01_edges: там сверка замороженных файлов шла не из корня репозитория).
# Вердиктов опыта не меняет. Вход — готовые разборы gha_out/orbit01_test_an/.
set -euo pipefail
out=$PWD/$1; A=$PWD/gha_out/orbit01_test_an; D=experiments/2026-12-07_ORBIT-01
{ date -u; python3 --version; grep -m1 'model name' /proc/cpuinfo; sha256sum $D/posthoc_edges.py $D/analyze_orbit.py gha_out/orbit01_test_an/{test,test_Tm50,test_Tp50,sens_drop100000}.json; } > "$out/machine.txt"
python3 $D/make_frozen.py $D/frozen.json --check > "$out/frozen_check.txt"
cd $D
python3 posthoc_edges.py "$A/test.json" "$A/test_Tm50.json" "$A/test_Tp50.json" "$A/sens_drop100000.json" "$out/edges.json" | tee "$out/edges.txt"
