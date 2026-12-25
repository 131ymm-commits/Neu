#!/usr/bin/env bash
# ONION-01, пилот: Haiku, те же двенадцать заданий × две ветви, повторы второй и третий. Готовое из первого задания не повторяется.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=2.6; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot join "$OUT/join" --model haiku --limit 2.60 --bodies gha_out/onion01_build/build --repeats 3 --threads 6 --prior gha_out/onion01_join1/join
