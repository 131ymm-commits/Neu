#!/usr/bin/env bash
# ONION-01, наборы случаев: правда от исходных программ и эталонов, повторяемость, покрытие, сверка двух эталонов и наивного стыка. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
rm -rf "$OUT/sets"
bash "$E/bench/images.sh" libs orig cover
python3 "$E/bench/sets.py" "$OUT" --only csvtomd,jtbl,ydiff,rst-lint
python3 "$E/bench/mutants.py" "$OUT" "$OUT" csvtomd --n 6
# третий запуск 25.12.2026: в первом не было папки tasks, во втором у двух исходников не было файла VERSION
