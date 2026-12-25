#!/usr/bin/env bash
# ONION-01, проба: первые платные вызовы, вся цепочка по разу - четыре шага переваривания, одно задание в двух ветвях, одна программа с нуля. В разбор не входит.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.95; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot scratch "$OUT/scratch" --model haiku --limit 0.20 --programs jtbl --repeats 1
pilot build "$OUT/build" --model haiku --limit 0.45 --groups разные --repeats 1
pilot join "$OUT/join" --model haiku --limit 0.30 --bodies "$OUT/build" --tasks D1 --repeats 1
