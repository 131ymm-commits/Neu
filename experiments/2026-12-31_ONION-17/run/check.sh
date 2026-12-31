#!/bin/bash
# Все проверки программы как есть.
set -eo pipefail
cp -r /w /scratch/p; cd /scratch/p
cargo nextest run --offline --no-fail-fast --color never 2>&1 | tail -80
