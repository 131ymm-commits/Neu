#!/bin/bash
# CVO-01, мощность с П3 и разбивкой П3 по задачам пилота (после cvo01_power2) — ШАБЛОН, в gha_par/cvo01_power3.sh копируется дословно.
# Без ключа и без запросов к API. Проверки кода на заглушках, затем analyze_cvo.py power на тех же 12 задачах T5 (n0 12), с разбивкой П3 по задачам:
# 4 задачи этапа 1d (gha_out/cvo01_pilot1d/*_n12.json) и 8 задач этапа 2 (gha_out/cvo01_pilot2/*_p2.json); K = 6 (K_eq пилота);
# остаток бюджета $5,9995 (steps.txt этапа 2). П3 — голосование совета как оценщик своего решения, Брайер доли «за» минус
# Брайер заявленной уверенности; добавлено после разбора этапа 2 (DESIGN.md §6, «Итог этапа 2»). Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
P=gha_out/cvo01_pilot1d
Q=gha_out/cvo01_pilot2
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_power3.sh"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py pilot_report.py analyze_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done
  sha256sum $P/items_n12.json $P/answers_n12.json $Q/items_p2.json $Q/answers_p2.json; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "мощность, ожидания и разбивка П3 по 12 задачам" bash -c "python3 $E/analyze_cvo.py power --items '$P/items_n12.json' '$Q/items_p2.json' --answers '$P/answers_n12.json' '$Q/answers_p2.json' --templates T5 --k 6 --budget-usd 5.9995 --sims 20000 --out '$OUT/power3.json' > '$OUT/power3.txt' 2>&1"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
