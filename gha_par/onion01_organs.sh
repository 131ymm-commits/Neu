#!/usr/bin/env bash
# ONION-01, пилот: счёт общих органов в сохранённых телах (план, §10). Вызовов модели нет, ключ не нужен. Сначала контроль с известным ответом на телах заглушки. Ещё один запуск после данных: добавлен полный список общих функций с именами программ; сама мера прежняя.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
python3 -B "$E/bench/test_organs.py"
bash "$E/bench/images.sh" libs orig
Z="$PWD/gha_out/onion01_sets"
python3 -B "$E/bench/organs.py" --control "$Z" gha_out/onion01_dry/good-build/bodies/mixed-r1-4.json.xz
D=""; for d in onion01_build onion01_join1 onion01_join2; do [ -d "gha_out/$d" ] && D="$D gha_out/$d"; done; echo "папки:$D"
[ -z "$D" ] || python3 -B "$E/bench/organs.py" "$OUT/organs.json" "$Z" $D
