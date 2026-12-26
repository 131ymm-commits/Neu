#!/bin/bash
# ELEPHANT-01: анализ теста — один раз, на раннере GitHub Actions, без голов и без ключа. Ответы голов — test/calls.jsonl.gz.
# Порядок и коды — analyze_job.sh; суммы зарегистрированных файлов — registered.sha256.
set -euo pipefail
OUT="$(realpath "$1")"
E="$(realpath experiments/2026-12-25_ELEPHANT-01)"
bash "$E/analyze_job.sh" "$OUT" config_test.json test registered.sha256
