#!/usr/bin/env bash
# ONION-01B, шаг 1: какие строки исполняет каждая команда готовых тел и до каких библиотек доходят исходные программы (план, §2). Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
python3 -B "$B/bench/test_count.py"
bash "$E/bench/images.sh" libs orig
G="$PWD/gha_out"
python3 -B "$B/bench/trace.py" "$OUT" "$G/onion01_sets" "$G"/onion01_build/build/bodies/yaml-r?-4.json.xz "$G"/onion01_build/build/bodies/mixed-r?-4.json.xz "$G"/onion01_sonnet/build/bodies/yaml-r1-4.json.xz
