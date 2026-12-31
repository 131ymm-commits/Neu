#!/bin/bash
# Все проверки программы как есть, затем сверка собранной программы с GNU tar на построенных архивах.
set -eo pipefail
cp -r /w /scratch/p; cd /scratch/p
cargo nextest run --offline --no-fail-fast --color never 2>&1 | tail -80 || echo "проверки не прошли"
cargo build --offline -q
tar --version | head -1
python3 -B /run17/corpus.py target/debug/targz /scratch/corpus
