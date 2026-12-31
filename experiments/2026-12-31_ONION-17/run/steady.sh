#!/bin/bash
# Внутри коробки: steady.sh whole|disk|corpus|clock СКОЛЬКО — повторы одного вида
set -eo pipefail
ulimit -v 6000000
python3 -B /run17/steady.py "$1" "$2" 2>&1
