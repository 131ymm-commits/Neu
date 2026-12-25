#!/usr/bin/env bash
# ONION-01, пилот: Haiku, двенадцать заданий на стыке × две ветви × три повтора. Предел 4,2 доллара.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-25_ONION-01/jobs/head.sh; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot join "$OUT/join" --model haiku --limit 4.2 --bodies gha_out/onion01_build/build --repeats 3 --threads 6
