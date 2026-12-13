#!/bin/bash
# CVO-01, разбор пилота этап 1 (DESIGN.md §6): pilot_report.py по выводу gha_out/cvo01_pilot1 (прогон 48396066855).
# Вызовов API нет, ключ не нужен. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
P=gha_out/cvo01_pilot1
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  for f in cvo.py test_cvo.py pilot_report.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done
  for f in items_pilot1.json answers_pilot1.json; do echo "sha256 $P/$f: $(sha256sum $P/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
LEFT=$(python3 -c "import json; a = json.load(open('$P/answers_pilot1.json', encoding='utf-8')); print(round(10.0 - 0.3 - float(a.get('spent_usd', 0.0)), 4))")
echo "остаток на этап 2 и тест (10 − 0,3 − траты пилота 1): $LEFT \$" | tee -a "$OUT/steps.txt"
step "разбор" bash -c "python3 $E/pilot_report.py --items $P/items_pilot1.json --answers $P/answers_pilot1.json --out '$OUT/report_pilot1.json' --budget-left-usd $LEFT > '$OUT/report_pilot1.txt' 2>&1"
