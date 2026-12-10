#!/bin/bash
# CVO-01, пилот этап 1 (трудность; DESIGN.md §6) — ШАБЛОН. В gha_par/cvo01_pilot1.sh копируется дословно только после слова
# автора о пределе трат CVO-01 и после того, как секрет ANTHROPIC_API_KEY задан. Задачи пилота в тест не входят (зёрна 900000+).
# T3, T4, T5, T6 × 4 задачи (зёрна 900000–900003); ветви S1, SK (k = 12), C (совет council.js, 1 раунд диалога), A; Haiku 5.5.
# Предел трат задания — $2,0 (оценка этапа $1–2; DESIGN.md §7). Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_cvo01_pilot1.sh"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан — пилот не запускается" | tee "$OUT/stop.txt"; exit 0; fi
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
step "задачи пилота" python3 $E/cvo.py gen --templates T3,T4,T5,T6 --seeds 900000:900003 --out "$OUT/items_pilot1.json"
# Прогон: предел общий на все запуски одного файла ответов; повторный запуск задания продолжает с места (DESIGN.md §7–8).
c=0; python3 $E/cvo.py run --items "$OUT/items_pilot1.json" --arms S1,SK,C,A --k 12 --rounds 1 --cap-usd 2.0 --workers 2 \
  --out "$OUT/answers_pilot1.json" > "$OUT/run.log" 2>&1 || c=$?
echo "прогон: код $c" | tee -a "$OUT/steps.txt"
python3 tools/raw_status.py "$OUT/answers_pilot1.json" | tee "$OUT/raw_status.txt"
step "счёт пилота" bash -c "python3 $E/cvo.py score --items '$OUT/items_pilot1.json' --answers '$OUT/answers_pilot1.json' --out '$OUT/score_pilot1.json' > '$OUT/score.log' 2>&1"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
