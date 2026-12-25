#!/usr/bin/env bash
# ONION-01, проба: первые платные вызовы, вся цепочка по разу - четыре шага переваривания, одно задание в двух ветвях, одна программа с нуля. Предел 0,6 доллара. В разбор не входит.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-25_ONION-01/jobs/head.sh; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot scratch "$OUT/scratch" --model haiku --limit 0.10 --programs jtbl --repeats 1
pilot build "$OUT/build" --model haiku --limit 0.35 --groups разные --repeats 1
pilot join "$OUT/join" --model haiku --limit 0.15 --bodies "$OUT/build" --tasks D1 --repeats 1
