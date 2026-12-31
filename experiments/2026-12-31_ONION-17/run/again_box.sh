#!/bin/bash
# Внутри коробки: again_box.sh ЧАСТЬ ВСЕГО — исправная программа против GNU tar, затем порчи.
set -eo pipefail
ulimit -v 6000000
cp -r /w/targz /scratch/p; cd /scratch/p
cargo build --offline -q
tar --version | head -1
if [ "$1" = 1 ]; then python3 -B /run17/corpus.py target/debug/targz /scratch/built; fi
odd=сошлось; python3 -B /run17/odd.py target/debug/targz 10000 $(($1 * 1000000)) | tee "/w/out/odd.txt" || odd="не сошлось"
python3 -B /run17/again.py /w/targz /w/out/again.jsonl "$1" "$2" 2>&1
[ "$odd" = сошлось ]
