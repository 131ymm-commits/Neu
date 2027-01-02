#!/bin/bash
# CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», тест, часть 3 из 4: T5, n0 12, зёрна 100052–100077 (PREREG-CVO-01 §12) — создано make_jobs_cvo.py; в gha_par/cvo01_test_3.sh копируется дословно.
# Повтор после сбоя — то же имя после коммита вывода прежней попытки: в конец gha_par/cvo01_test_3.sh дописывается строка «# попытка N»
# (замок cmp такие строки не считает), прогон продолжает с места по $OUT/answers.json, предел трат — общий на все попытки.
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" bash -c 'cmp <(grep -v "^# попытка " "$1") <(grep -v "^# попытка " "$2")' _ "$0" "$E/jobs/cvo01_test_3.sh"
step "хеши регистрации" python3 $E/prereg_hashes_cvo.py --verify
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — тест не запускается" | tee "$OUT/stop.txt"; exit 0; fi
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py analyze_cvo.py pilot_report.py test_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee -a "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
step "задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 100052:100077 --n0 12 --out '$OUT/items.json' | tee -a '$OUT/gen.log'"
c=0; ANTHROPIC_LOG=info python3 $E/cvo.py run --items "$OUT/items.json" --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --out "$OUT/answers.json" >> "$OUT/run.log" 2>&1 || c=$?
echo "прогон: код $c; по всем попыткам — повторов SDK: $(grep -c 'Retrying request' "$OUT/run.log" || true); запросов: $(grep -c 'HTTP Request:' "$OUT/run.log" || true); ответов 429: $(grep -c 'HTTP/[0-9.]* 429' "$OUT/run.log" || true); ответов 5xx: $(grep -c 'HTTP/[0-9.]* 5[0-9][0-9]' "$OUT/run.log" || true)" | tee -a "$OUT/steps.txt"
grep "^готово:" "$OUT/run.log" | tail -1 | tee -a "$OUT/steps.txt" || true   # задач, вызовов, потрачено, ошибка — для SPEND.md
python3 tools/raw_status.py "$OUT/answers.json" | tee -a "$OUT/raw_status.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
