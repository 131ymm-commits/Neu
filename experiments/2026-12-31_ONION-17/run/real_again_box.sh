#!/bin/bash
# Внутри коробки: собрать программу и сверить её с GNU tar на архивах из /w/arc.
set -eo pipefail
cp -r /w/targz /scratch/p; cd /scratch/p
cargo build --offline -q
tar --version | head -1
python3 -B /run17/odd.py target/debug/targz /w/arc
