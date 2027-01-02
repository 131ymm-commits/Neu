#!/bin/bash
# CVO-01: второй способ (recheck_cvo.py, коммит 439523d3) и числа отчёта (report_cvo.py, коммит 14a965dc) по выводу разбора теста
# (gha_out/cvo01_test_an, прогон 48498137702) — PREREG-CVO-01 §12, п. 5. ШАБЛОН, в gha_par/cvo01_recheck.sh копируется дословно.
# Оба скрипта написаны и проверены на заглушке до разбора теста. Без ключа и без запросов к API; только стандартная библиотека.
# Второй способ считает П1–П3 заново по items.json и answers.json частей (не по rows разбора) и сверяет с analysis.json.
# Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
T=gha_out/cvo01_test
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_recheck.sh"
step "хеши регистрации" python3 $E/prereg_hashes_cvo.py --verify
export PYTHONDONTWRITEBYTECODE=1
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import platform; print('python', platform.python_version())"
  for f in recheck_cvo.py report_cvo.py power4_numbers.py analyze_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done
  sha256sum gha_out/cvo01_test_an/analysis.json ${T}_1/answers.json ${T}_2/answers.json ${T}_3/answers.json ${T}_4/answers.json; } | tee "$OUT/machine.txt"
c=0; python3 $E/recheck_cvo.py --items ${T}_1/items.json ${T}_2/items.json ${T}_3/items.json ${T}_4/items.json \
  --answers ${T}_1/answers.json ${T}_2/answers.json ${T}_3/answers.json ${T}_4/answers.json \
  --analysis gha_out/cvo01_test_an/analysis.json --out "$OUT/recheck.json" > "$OUT/recheck.txt" 2>&1 || c=$?
echo "второй способ: код $c (0 — совпал, 1 — расхождение)" | tee -a "$OUT/steps.txt"
c=0; python3 $E/report_cvo.py --analysis gha_out/cvo01_test_an/analysis.json --recheck "$OUT/recheck.json" \
  --parts ${T}_1 ${T}_2 ${T}_3 ${T}_4 --dest "$OUT" > "$OUT/report_numbers.txt" 2>&1 || c=$?
echo "числа отчёта: код $c" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
