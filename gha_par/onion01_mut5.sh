#!/usr/bin/env bash
# ONION-01, сила проверок: сорок мутантов на каждую программу (правка в строке, которую случаи проходят). Наборы - из коммита gha_out/onion01_sets. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig
sha256sum gha_out/onion01_sets/sets/*.xz
python3 -B "$E/bench/mutants.py" gha_out/onion01_sets "$OUT" yamale --n 40
# yamale отдельно: в onion01_mut4 её копия не прошла 32 случая из-за чужого пути в выводе (правка inside/mutate.py), те числа не годятся
