#!/bin/bash
# ELEPHANT-02: закрывающая проверка на архиве ELEPHANT-01 (experiments/2026-12-25_ELEPHANT-02/ARCHIVE-CHECK.md): узнаёт ли порог 16 разрез на длинных папках.
# Правило закоммичено до этого задания. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
python3 -m pip install -q numpy==2.5.3
cd experiments/2026-12-25_ELEPHANT-02
sha256sum archive_check.py ARCHIVE-CHECK.md e2_prompts.py config.json ../2026-12-25_ELEPHANT-01/test/calls.jsonl.gz ../../gha_out/elephant01_analyze/results.json | tee "$OUT/versions.txt"
python3 archive_check.py rivals --out "$OUT/rivals.json" | tee "$OUT/rivals.txt"
python3 archive_check.py count --out "$OUT/archive.json"
