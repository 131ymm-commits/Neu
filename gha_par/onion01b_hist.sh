#!/usr/bin/env bash
# ONION-01B, шаг 1: вся история восьми программ до закреплённой правки, без имён людей (план - experiments/2026-12-26_ONION-01B/PLAN-COUNT.md, §3). Вызовов модели нет, ключ не нужен.
set -euo pipefail
# Второй прогон: программа без расширения (shyaml до 2018 года) - тоже собственный код, DEVIATIONS.md, п. 1.
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
python3 -B "$B/bench/test_count.py"
python3 -B "$B/bench/history.py" "$OUT" "$E/programs.json"
