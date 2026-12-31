#!/bin/bash
# Внутри коробки: part.sh mutants|situations|judges ЧАСТЬ ВСЕГО
set -eo pipefail
ulimit -v 6000000
python3 -B "/run17/$1.py" /w/targz /run17/contracts_items "/w/out/$1.jsonl" "$2" "$3" 2>&1
