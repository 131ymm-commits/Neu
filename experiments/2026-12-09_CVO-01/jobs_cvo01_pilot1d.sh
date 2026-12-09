#!/bin/bash
# CVO-01, пилот этап 1d (T5 с меньшим числом примеров; DESIGN.md §6) — ШАБЛОН, в gha_par/cvo01_pilot1d.sh копируется дословно.
# Повод: на этапе 1c (effort low) доля решённых проходами SK у T5 — 0,708, выше полосы 30–70 %; у T6 — 0,146, ниже. По правилу DESIGN §6 — T5 с меньшим n0.
# T5 × 4 задачи на зёрнах 900008–900011 (те же, что у T5 в 1c; в тест не входят), два уровня: n0 12 и n0 8.
# Ветви S1, SK (k = 12), C (совет council.js, 1 раунд диалога), A; Haiku 5.5, effort low, max_tokens 32 000.
# Предел трат — $0,45 на уровень, всего $0,9: остаток от $10 после 1c — $7,4515, правило — не больше остатка минус $0,3 (SPEND.md).
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_pilot1d.sh"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — пилот не запускается" | tee "$OUT/stop.txt"; exit 0; fi
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py pilot_report.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
for N in 12 8; do
  step "задачи n0 $N" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 900008:900011 --n0 $N --out '$OUT/items_n$N.json' | tee -a '$OUT/gen.log'"
done
# Те же ли функции, что у T5 в 1c (n0 20): печатается только «да / нет» по зерну и число примеров, без формул.
python3 - "$OUT" <<'PY' | tee -a "$OUT/steps.txt"
import json, sys
o = sys.argv[1]
base = {it['id']: it['secret']['formula'] for it in json.load(open('gha_out/cvo01_pilot1c/items_pilot1c.json', encoding='utf-8'))['items']}
for n in (12, 8):
    its = json.load(open(f'{o}/items_n{n}.json', encoding='utf-8'))['items']
    print(f'n0 {n}: та же функция, что в 1c: ' + ', '.join(f"{it['id']} {'да' if base.get(it['id']) == it['secret']['formula'] else 'нет'}" for it in its)
          + '; примеров: ' + str([it['gen']['n_examples'] for it in its]))
PY
# Прогоны уровней по очереди; у каждого свой файл ответов и свой предел (DESIGN.md §7–8).
for N in 12 8; do
  c=0; python3 $E/cvo.py run --items "$OUT/items_n$N.json" --arms S1,SK,C,A --k 12 --rounds 1 --cap-usd 0.45 --workers 2 \
    --max-tokens 32000 --timeout-s 500 --effort low --out "$OUT/answers_n$N.json" > "$OUT/run_n$N.log" 2>&1 || c=$?
  echo "прогон n0 $N: код $c" | tee -a "$OUT/steps.txt"
  python3 tools/raw_status.py "$OUT/answers_n$N.json" | tee -a "$OUT/raw_status.txt"
  step "счёт n0 $N" bash -c "python3 $E/cvo.py score --items '$OUT/items_n$N.json' --answers '$OUT/answers_n$N.json' --out '$OUT/score_n$N.json' > '$OUT/score_n$N.log' 2>&1"
done
LEFT=$(python3 -c "import json; s = sum(float(json.load(open(f'$OUT/answers_n{n}.json', encoding='utf-8')).get('spent_usd', 0.0)) for n in (12, 8)); print(round(10.0 - 0.3 - 1.3832 - 0.6809 - 0.4844 - s, 4))")
echo "остаток на этап 2 и тест (10 − 0,3 − 1,3832 этапа 1 − 0,6809 этапа 1b − 0,4844 этапа 1c − траты 1d): $LEFT \$" | tee -a "$OUT/steps.txt"
for N in 12 8; do
  step "разбор n0 $N" bash -c "python3 $E/pilot_report.py --items '$OUT/items_n$N.json' --answers '$OUT/answers_n$N.json' --out '$OUT/report_n$N.json' --budget-left-usd $LEFT > '$OUT/report_n$N.txt' 2>&1"
done
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
