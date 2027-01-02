#!/bin/bash
# GENOME, пост-хок разбор на раннере (14.12.2026; написан после исходов Z1–Z13 в gha_out/kgen_sum, коммит a026ccb6; вердиктов не меняет):
# парные интервалы буфера мутаций (dup против пилота и grow), ход потерь копий во фракционировании, сжатие на одну копию.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/genome_post.py --selftest | tee "$OUT/selftest.txt"
python3 kid/genome_post.py --dir gha_out/kgen_sum --logs gha_out --out "$OUT" | tee "$OUT/summary.txt"
