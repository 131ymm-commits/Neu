#!/bin/bash
# CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», сухой прогон всей цепочки теста на заглушке (PREREG-CVO-01 §12) — создано make_jobs_cvo.py; в gha_par/cvo01_test_dry.sh копируется дословно.
# Повтор после сбоя — то же имя после коммита вывода прежней попытки: в конец gha_par/cvo01_test_dry.sh дописывается строка «# попытка N»
# (замок cmp такие строки не считает), прогон продолжает с места по $OUT/answers.json, предел трат — общий на все попытки.
# Ключ — только секрет, не печатается. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" bash -c 'cmp <(grep -v "^# попытка " "$1") <(grep -v "^# попытка " "$2")' _ "$0" "$E/jobs/cvo01_test_dry.sh"
# сухой прогон идёт до регистрации: сверка хешей — для сведения, без остановки
python3 $E/prereg_hashes_cvo.py --verify 2>&1 | tee -a "$OUT/steps.txt" || true
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py analyze_cvo.py pilot_report.py test_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee -a "$OUT/machine.txt"
step "проверки кода на заглушках" bash -o pipefail -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
TMP=$(mktemp -d)   # задачи с правдой и ответы заглушки — во временной папке, не в репозитории; в $OUT — логи и разбор
mkdir -p "$TMP/part1" "$OUT/part1"
step "часть 1: задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 100000:100025 --n0 12 --out '$TMP/part1/items.json' > '$OUT/part1/gen.log'"
step "часть 1: прогон на заглушке" bash -c "python3 $E/cvo.py run --items '$TMP/part1/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/part1/answers.json' > '$OUT/part1/run.log' 2>&1"
mkdir -p "$TMP/part2" "$OUT/part2"
step "часть 2: задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 100026:100051 --n0 12 --out '$TMP/part2/items.json' > '$OUT/part2/gen.log'"
step "часть 2: прогон на заглушке" bash -c "python3 $E/cvo.py run --items '$TMP/part2/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/part2/answers.json' > '$OUT/part2/run.log' 2>&1"
mkdir -p "$TMP/part3" "$OUT/part3"
step "часть 3: задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 100052:100077 --n0 12 --out '$TMP/part3/items.json' > '$OUT/part3/gen.log'"
step "часть 3: прогон на заглушке" bash -c "python3 $E/cvo.py run --items '$TMP/part3/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/part3/answers.json' > '$OUT/part3/run.log' 2>&1"
mkdir -p "$TMP/part4" "$OUT/part4"
step "часть 4: задачи" bash -o pipefail -c "python3 $E/cvo.py gen --templates T5 --seeds 100078:100100 --n0 12 --out '$TMP/part4/items.json' > '$OUT/part4/gen.log'"
step "часть 4: прогон на заглушке" bash -c "python3 $E/cvo.py run --items '$TMP/part4/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.366 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/part4/answers.json' > '$OUT/part4/run.log' 2>&1"
c=0; python3 $E/analyze_cvo.py analyze --items $TMP/part1/items.json $TMP/part2/items.json $TMP/part3/items.json $TMP/part4/items.json --answers $TMP/part1/answers.json $TMP/part2/answers.json $TMP/part3/answers.json $TMP/part4/answers.json --out "$OUT/analysis_stub.json" > "$OUT/analysis_stub.txt" 2>&1 || c=$?
echo "разбор ответов заглушки: код $c; СТОП «ответы заглушки»: $(grep -c 'ответы заглушки' "$OUT/analysis_stub.txt" || true)" | tee -a "$OUT/steps.txt"
step "разбор с снятой пометкой заглушки" bash -c "python3 $E/dry_test_cvo.py --items $TMP/part1/items.json $TMP/part2/items.json $TMP/part3/items.json $TMP/part4/items.json --answers $TMP/part1/answers.json $TMP/part2/answers.json $TMP/part3/answers.json $TMP/part4/answers.json --out '$OUT/analysis_dry.json' > '$OUT/analysis_dry.txt' 2>&1"
mkdir -p "$TMP/cap" "$OUT/cap"
step "упор в предел трат: прогон 3 задач" bash -c "python3 $E/cvo.py run --items '$TMP/part1/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 0.021401 --est-item-usd 0.0001 --workers 1 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/cap/answers.json' --limit 3 > '$OUT/cap/run.log' 2>&1"
step "упор в предел трат: одна отброшена посреди задачи, остальные не начаты, потрачено не больше предела" bash -o pipefail -c "python3 $E/dry_test_cvo.py --cap-check '$TMP/cap/answers.json' --cap-items 3 | tee '$OUT/cap/check.txt'"
mkdir -p "$TMP/mix1"
step "часть 1: смешанные ответы и сбои API в совете, попытка 1" bash -c "python3 $E/cvo.py run --items '$TMP/part1/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix1/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part1/mix_run.log' 2>&1"
step "часть 1: смешанные ответы и сбои API в совете, попытка 2" bash -c "python3 $E/cvo.py run --items '$TMP/part1/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix1/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part1/mix_run.log' 2>&1"
grep "^готово:" "$OUT/part1/mix_run.log" | sed "s/^/часть 1, смешанные: /" | tee -a "$OUT/steps.txt" || true
mkdir -p "$TMP/mix2"
step "часть 2: смешанные ответы и сбои API в совете, попытка 1" bash -c "python3 $E/cvo.py run --items '$TMP/part2/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix2/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part2/mix_run.log' 2>&1"
step "часть 2: смешанные ответы и сбои API в совете, попытка 2" bash -c "python3 $E/cvo.py run --items '$TMP/part2/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix2/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part2/mix_run.log' 2>&1"
grep "^готово:" "$OUT/part2/mix_run.log" | sed "s/^/часть 2, смешанные: /" | tee -a "$OUT/steps.txt" || true
mkdir -p "$TMP/mix3"
step "часть 3: смешанные ответы и сбои API в совете, попытка 1" bash -c "python3 $E/cvo.py run --items '$TMP/part3/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix3/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part3/mix_run.log' 2>&1"
step "часть 3: смешанные ответы и сбои API в совете, попытка 2" bash -c "python3 $E/cvo.py run --items '$TMP/part3/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.5442 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix3/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part3/mix_run.log' 2>&1"
grep "^готово:" "$OUT/part3/mix_run.log" | sed "s/^/часть 3, смешанные: /" | tee -a "$OUT/steps.txt" || true
mkdir -p "$TMP/mix4"
step "часть 4: смешанные ответы и сбои API в совете, попытка 1" bash -c "python3 $E/cvo.py run --items '$TMP/part4/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.366 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix4/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part4/mix_run.log' 2>&1"
step "часть 4: смешанные ответы и сбои API в совете, попытка 2" bash -c "python3 $E/cvo.py run --items '$TMP/part4/items.json' --arms S1,SK,C,A --k 6 --rounds 1 --cap-usd 1.366 --est-item-usd 0.047511 --workers 2 --max-tokens 32000 --timeout-s 500 --effort low --stub --out '$TMP/mix4/answers.json' --stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C: >> '$OUT/part4/mix_run.log' 2>&1"
grep "^готово:" "$OUT/part4/mix_run.log" | sed "s/^/часть 4, смешанные: /" | tee -a "$OUT/steps.txt" || true
step "разбор смешанных ответов (оба варианта замка)" bash -c "python3 $E/dry_test_cvo.py --items $TMP/part1/items.json $TMP/part2/items.json $TMP/part3/items.json $TMP/part4/items.json --answers $TMP/mix1/answers.json $TMP/mix2/answers.json $TMP/mix3/answers.json $TMP/mix4/answers.json --out '$OUT/analysis_mix.json' > '$OUT/analysis_mix.txt' 2>&1"
rm -rf "$TMP"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
# попытка 2
