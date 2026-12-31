#!/bin/bash
# Внутри коробки: again_box.sh ЧАСТЬ ВСЕГО [ФАЙЛ…] — построенные архивы против GNU tar, порчи; исправную программу отдать наружу.
set -eo pipefail
ulimit -v 6000000
cp -r /w/targz /scratch/p; cd /scratch/p
cargo build --offline -q
cp target/debug/targz /w/out/targz
if [ "$1" = 1 ]; then tar --version | head -1; python3 -B /run17/corpus.py target/debug/targz /scratch/built; fi
python3 -B /run17/again.py /w/targz /w/out/again.jsonl "$@" 2>&1
