#!/usr/bin/env bash
# ONION-01, пилот: Haiku, двенадцать заданий на стыке × две ветви, первый повтор. По нему решается, платить ли за остальные (план, §8).
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=1.6; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot join "$OUT/join" --model haiku --limit 1.60 --bodies gha_out/onion01_build/build --repeats 1 --threads 6
