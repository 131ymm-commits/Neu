#!/bin/bash
# CVO-01, пилот этап 2 (мощность; DESIGN.md §6) — ШАБЛОН, в gha_par/cvo01_pilot2.sh копируется дословно.
# Уровень по правилу этапа 1d: T5, n0 12. Ещё 8 задач на зёрнах 900012–900019 (в тест не входят); вместе с 4 задачами 1d при n0 12 — 12.
# Ветви S1, SK (k = 12), C (совет council.js, 1 раунд диалога), A; Haiku 5.5, effort low, max_tokens 32 000, тайм-аут клиента 500 с.
# Проба для теста: 4 задачи в полёте и журнал SDK уровня INFO (строки запросов и повторов, без заголовков) — счёт повторов и ответов 429.
# Предел трат — $0,8: остаток от $10 после 1d — $6,8979, правило — не больше остатка минус $0,3 (SPEND.md).
# Дальше в том же задании: разбор этапа 2, разбор 12 задач вместе, мощность и ожидания (analyze_cvo.py power) при остатке бюджета.
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
P=gha_out/cvo01_pilot1d
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_pilot2.sh"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — пилот не запускается" | tee "$OUT/stop.txt"; exit 0; fi
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py pilot_report.py analyze_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
step "задачи этапа 2" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 900012:900019 --n0 12 --out '$OUT/items_p2.json' | tee -a '$OUT/gen.log'"
c=0; ANTHROPIC_LOG=info python3 $E/cvo.py run --items "$OUT/items_p2.json" --arms S1,SK,C,A --k 12 --rounds 1 --cap-usd 0.8 --workers 4 \
  --max-tokens 32000 --timeout-s 500 --effort low --out "$OUT/answers_p2.json" > "$OUT/run_p2.log" 2>&1 || c=$?
echo "прогон этапа 2: код $c; запросов: $(grep -c 'HTTP Request:' "$OUT/run_p2.log" || true); повторов SDK: $(grep -c 'Retrying request' "$OUT/run_p2.log" || true); ответов 429: $(grep -c 'HTTP/[0-9.]* 429' "$OUT/run_p2.log" || true); ответов 5xx: $(grep -c 'HTTP/[0-9.]* 5[0-9][0-9]' "$OUT/run_p2.log" || true)" | tee -a "$OUT/steps.txt"
python3 tools/raw_status.py "$OUT/answers_p2.json" | tee -a "$OUT/raw_status.txt"
step "счёт этапа 2" bash -c "python3 $E/cvo.py score --items '$OUT/items_p2.json' --answers '$OUT/answers_p2.json' --out '$OUT/score_p2.json' > '$OUT/score_p2.log' 2>&1"
LEFT=$(python3 -c "import json; s = float(json.load(open('$OUT/answers_p2.json', encoding='utf-8')).get('spent_usd', 0.0)); print(round(10.0 - 0.3 - 1.3832 - 0.6809 - 0.4844 - 0.5536 - s, 4))")
echo "остаток на тест (10 − 0,3 − 1,3832 − 0,6809 − 0,4844 − 0,5536 этапов 1–1d − траты этапа 2): $LEFT \$" | tee -a "$OUT/steps.txt"
step "разбор этапа 2" bash -c "python3 $E/pilot_report.py --items '$OUT/items_p2.json' --answers '$OUT/answers_p2.json' --out '$OUT/report_p2.json' --budget-left-usd $LEFT > '$OUT/report_p2.txt' 2>&1"
step "разбор 12 задач (1d при n0 12 + этап 2)" bash -c "python3 $E/pilot_report.py --items '$P/items_n12.json' '$OUT/items_p2.json' --answers '$P/answers_n12.json' '$OUT/answers_p2.json' --templates T5 --out '$OUT/report_all.json' --budget-left-usd $LEFT > '$OUT/report_all.txt' 2>&1"
step "мощность и ожидания по 12 задачам" bash -c "python3 $E/analyze_cvo.py power --items '$P/items_n12.json' '$OUT/items_p2.json' --answers '$P/answers_n12.json' '$OUT/answers_p2.json' --templates T5 --budget-usd $LEFT --sims 20000 --out '$OUT/power.json' > '$OUT/power.txt' 2>&1"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
