#!/bin/bash
# Сводка KIDLAB-01 волны 1 (разведка; утечка любопытства — ERRORS № 393). Анализ — на раннере по правилу сторонних мощностей.
set -euo pipefail
OUT="$1"
pip install -q numpy
cd kid && python3 lab_summary.py ../gha_out "../$OUT/summary.json" lab_ | tee "../$OUT/summary.txt"
