#!/bin/bash
# ELEPHANT-02: анализ теста — один раз, на раннере GitHub Actions, без голов и без ключа. Ответы голов — test/calls.jsonl.gz.
# Порядок и коды шагов — job.sh; суммы зарегистрированных файлов — registered.sha256.
set -euo pipefail
OUT="$(realpath "$1")"
bash experiments/2026-12-25_ELEPHANT-02/job.sh "$OUT" test 3001-3060 registered.sha256
