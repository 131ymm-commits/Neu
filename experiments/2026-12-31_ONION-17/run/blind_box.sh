#!/bin/bash
# Внутри коробки: на каком входе видна каждая порча, которой не заметил никто
set -eo pipefail
ulimit -v 6000000
python3 -B /run17/blind.py /w/targz /w/result.json /w/blind.json /w/mutants.jsonl
