#!/bin/bash
# CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», разбор теста (PREREG-CVO-01 §12) — создано make_jobs_cvo.py; в gha_par/cvo01_test_an.sh копируется дословно.
# Повтор после сбоя — то же имя после коммита вывода прежней попытки: в конец gha_par/cvo01_test_an.sh дописывается строка «# попытка N»
# (замок cmp такие строки не считает), прогон продолжает с места по $OUT/answers.json, предел трат — общий на все попытки.
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" bash -c 'cmp <(grep -v "^# попытка " "$1") <(grep -v "^# попытка " "$2")' _ "$0" "$E/jobs/cvo01_test_an.sh"
step "хеши регистрации" python3 $E/prereg_hashes_cvo.py --verify
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py analyze_cvo.py pilot_report.py test_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee -a "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
sha256sum gha_out/cvo01_test_1/items.json gha_out/cvo01_test_2/items.json gha_out/cvo01_test_3/items.json gha_out/cvo01_test_4/items.json gha_out/cvo01_test_1/answers.json gha_out/cvo01_test_2/answers.json gha_out/cvo01_test_3/answers.json gha_out/cvo01_test_4/answers.json | tee -a "$OUT/machine.txt"
c=0; python3 $E/analyze_cvo.py analyze --items gha_out/cvo01_test_1/items.json gha_out/cvo01_test_2/items.json gha_out/cvo01_test_3/items.json gha_out/cvo01_test_4/items.json --answers gha_out/cvo01_test_1/answers.json gha_out/cvo01_test_2/answers.json gha_out/cvo01_test_3/answers.json gha_out/cvo01_test_4/answers.json --out "$OUT/analysis.json" > "$OUT/analysis.txt" 2>&1 || c=$?
echo "разбор: код $c (1 — СТОП, вердикта нет)" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
