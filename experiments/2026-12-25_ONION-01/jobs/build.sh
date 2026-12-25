#!/usr/bin/env bash
# ONION-01, пилот: Haiku переваривает восемь программ в общие тела (2 набора × 3 тела × 4 шага) и пишет те же восемь с нуля по справке.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=3.5; source experiments/2026-12-25_ONION-01/jobs/paid.sh
RC=0; pilot build "$OUT/build" --model haiku --limit 2.70 --repeats 3 --threads 2 || RC=$?
pilot scratch "$OUT/scratch" --model haiku --limit 0.80 --repeats 1 --threads 4 || RC=$?
exit $RC
