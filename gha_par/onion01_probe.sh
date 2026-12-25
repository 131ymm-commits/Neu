#!/usr/bin/env bash
# ONION-01, проба без денег: принимает ли API наш запрос (счёт токенов платы не берёт) и сколько токенов занимают исходники, справка, примеры и задания.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot probe "$OUT/haiku" --model haiku --limit 0
pilot probe "$OUT/sonnet" --model sonnet --limit 0
