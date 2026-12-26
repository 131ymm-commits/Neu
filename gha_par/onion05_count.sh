#!/bin/bash
# ONION-05: сколько одного и того же в клонах Adobe и в чужих программах (план - experiments/2026-12-26_ONION-05/PLAN.md). Бесплатно.
# Чужой код только читается как текст: не собирается и не запускается. Сначала проверки на заглушках, потом счёт. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion05"; B=experiments/2026-12-26_ONION-05/bench; mkdir -p "$W"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5; free -g; nproc; df -h "$RUNNER_TEMP"; zstd --version
python3 -B "$B/test_count.py" "$W/test" | tail -12
python3 -B "$B/count.py" "$OUT" "$W/run" || echo "есть шаги с ошибкой, разбор идёт дальше"
python3 -B "$B/analyze.py" "$OUT/count.json" > "$OUT/rules.txt"
