#!/bin/bash
# ELEPHANT-02: пилот (зёрна 2001–2020 из архива ELEPHANT-01, вне теста) — тесты кода, правда фраз и задач, анализ, пересчёт, мощность. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
bash experiments/2026-12-25_ELEPHANT-02/job.sh "$OUT" pilot 2001-2020 "" power
