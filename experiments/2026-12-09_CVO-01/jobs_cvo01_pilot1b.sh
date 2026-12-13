#!/bin/bash
# CVO-01, пилот этап 1b (обрывы; DESIGN.md §6) — ШАБЛОН, в gha_par/cvo01_pilot1b.sh копируется дословно.
# Повод: на этапе 1 у T6 обрывы по max_tokens 16 000 — 17 из 48 проходов SK без ответа. Здесь max_tokens 32 000, тайм-аут клиента 500 с.
# T6 × 4 задачи (зёрна 900004–900007, в тест не входят); ветви S1, SK (k = 12), C (совет council.js, 1 раунд диалога), A; Haiku 5.5.
# Предел трат задания — $0,9: остаток от $10 после этапа 1 — $8,6168, правило — не больше остатка минус $0,3 (SPEND.md).
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_pilot1b.sh"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — пилот не запускается" | tee "$OUT/stop.txt"; exit 0; fi
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py pilot_report.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
step "задачи пилота" python3 $E/cvo.py gen --templates T6 --seeds 900004:900007 --out "$OUT/items_pilot1b.json"
# Прогон: предел общий на все запуски одного файла ответов; повторный запуск задания продолжает с места (DESIGN.md §7–8).
c=0; python3 $E/cvo.py run --items "$OUT/items_pilot1b.json" --arms S1,SK,C,A --k 12 --rounds 1 --cap-usd 0.9 --workers 2 \
  --max-tokens 32000 --timeout-s 500 --out "$OUT/answers_pilot1b.json" > "$OUT/run.log" 2>&1 || c=$?
echo "прогон: код $c" | tee -a "$OUT/steps.txt"
python3 tools/raw_status.py "$OUT/answers_pilot1b.json" | tee "$OUT/raw_status.txt"
step "счёт пилота" bash -c "python3 $E/cvo.py score --items '$OUT/items_pilot1b.json' --answers '$OUT/answers_pilot1b.json' --out '$OUT/score_pilot1b.json' > '$OUT/score.log' 2>&1"
LEFT=$(python3 -c "import json; a = json.load(open('$OUT/answers_pilot1b.json', encoding='utf-8')); print(round(10.0 - 0.3 - 1.3832 - float(a.get('spent_usd', 0.0)), 4))")
echo "остаток на этап 2 и тест (10 − 0,3 − 1,3832 этапа 1 − траты 1b): $LEFT \$" | tee -a "$OUT/steps.txt"
step "разбор" bash -c "python3 $E/pilot_report.py --items '$OUT/items_pilot1b.json' --answers '$OUT/answers_pilot1b.json' --out '$OUT/report_pilot1b.json' --budget-left-usd $LEFT > '$OUT/report_pilot1b.txt' 2>&1"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
