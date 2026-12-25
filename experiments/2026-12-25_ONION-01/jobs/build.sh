#!/usr/bin/env bash
# ONION-01, пилот: Haiku переваривает восемь программ в общие тела (2 набора × 3 тела × 4 шага) и пишет те же восемь с нуля по справке. Предел 3,5 доллара.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-25_ONION-01/jobs/head.sh; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot build "$OUT/build" --model haiku --limit 2.7 --repeats 3 --threads 6
pilot scratch "$OUT/scratch" --model haiku --limit 0.8 --repeats 1 --threads 6
