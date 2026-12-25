#!/usr/bin/env bash
# ONION-01, наборы случаев: правда от исходных программ и эталонов, повторяемость, покрытие, сверка двух эталонов и наивного стыка. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
rm -rf "$OUT/sets"
bash "$E/bench/images.sh" libs orig cover
python3 "$E/bench/sets.py" "$OUT" --only shyaml,cfn-flip,remarshal,yamale,csvtomd,jtbl,ydiff,rst-lint
rm -f "$OUT/mutants.json"
# пятый запуск 25.12.2026: случаи remarshal, yamale и cfn-flip доработаны по покрытию, деление у программ - простая случайная выборка; мутанты - отдельными заданиями
