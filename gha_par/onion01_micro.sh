#!/usr/bin/env bash
# ONION-01, проба: первые платные вызовы, вся цепочка по разу - четыре шага переваривания, одно задание в двух ветвях, одна программа с нуля. В разбор не входит.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.95; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot scratch "$OUT/scratch" --model haiku --limit 0.20 --programs jtbl --repeats 1
pilot build "$OUT/build" --model haiku --limit 0.45 --groups разные --repeats 1
pilot join "$OUT/join" --model haiku --limit 0.30 --bodies "$OUT/build" --tasks D1 --repeats 1
# бесплатно: разбор и второй счёт на первых настоящих записях; оба обязаны сойтись до больших трат (совет 100, раздел 4)
python3 -B "$E/bench/analyze.py" "$OUT/pilot.json" "$OUT/scratch" "$OUT/build" "$OUT/join" > "$OUT/analyze.txt"
python3 -B "$E/bench/recount.py" "$OUT/pilot.json" "$OUT/scratch" "$OUT/build" "$OUT/join"
