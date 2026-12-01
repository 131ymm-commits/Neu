#!/bin/bash
# CHILD-03: сухой прогон обвязки заданий на заглушках (совет 81, «что проверить первым», п. 4, и пп. 14, 17–19).
# Проверяется: job_lib.sh — сверка файлов с коммитом, код прогонов против кода мира, суммы вывода (каждая проверка — и на отказ);
# разбиение теста на 10 частей (раннер не совпадает с клеткой); генераторы заданий теста, анализа и отчёта (подстановка хеша, синтаксис, отказ без вывода частей).
# Данные — пилот CHILD-03 (сиды 970–979) и заглушки. Тестовые сиды 160–179 здесь не считаются: run_child03.py зовётся только для списка заданий.
set -uo pipefail
OUT="$(realpath "$1")"; ROOT="$(pwd)"; REG="${GITHUB_SHA:-$(git rev-parse HEAD)}"
E=experiments/2026-11-30_CHILD-03
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/job_lib.sh $E/make_test_jobs.sh $E/make_analyze_job.sh $E/make_report_job.sh $E/test_analyze_job.sh.tmpl $E/report_job.sh.tmpl $E/run_child03.py $E/child03.py gha_out/child03_pilot_?/runs.tar.gz; } | tee "$OUT/machine.txt"
source "$E/job_lib.sh"
T=$(mktemp -d); mkdir -p "$T/o"; ok=0; bad=0
quiet() { ( OUT="$T/o"; "$@" ) >> "$OUT/dry_detail.log" 2>&1; }          # проверки библиотеки пишут в свой каталог, а не в steps.txt задания
expect() {                                                                  # expect <0|1> <название> <команда...>
  local want="$1" name="$2" got; shift 2
  quiet "$@"; got=$?; [ "$got" -ne 0 ] && got=1
  if [ "$got" = "$want" ]; then ok=$((ok + 1)); echo "  ok  $name" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  $name (код $got, ждали $want)" | tee -a "$OUT/dry.txt"; fi
}
FILES_A="job_lib.sh child03a_analyze.py child03_analyze.py child02_analyze.py child01_analyze.py secondary01r.py stats01.py child03.py child02.py evo01.py evo02.py evo03.py evo04.py truth.py recheck03.py recheck03a.py tasks_selected.json"

# ── А. сверка с коммитом ──
expect 0 "сверка: все файлы анализа совпадают с текущим коммитом" check_registered "$REG" "$E" $FILES_A
echo "# правка" >> "$E/evo04.py"
expect 1 "сверка: изменённый evo04.py ловится" check_registered "$REG" "$E" $FILES_A
git checkout -q -- "$E/evo04.py"
expect 0 "сверка: после возврата evo04.py снова проходит" check_registered "$REG" "$E" evo04.py
expect 1 "сверка: файла нет в каталоге — отказ" check_registered "$REG" "$E" no_such_file.py
echo "x" > "$E/dry_new_file.tmp"
expect 1 "сверка: файла нет в коммите — отказ" check_registered "$REG" "$E" dry_new_file.tmp
rm -f "$E/dry_new_file.tmp"
expect 1 "сверка: несуществующий коммит — отказ" check_registered 0000000000000000000000000000000000000000 "$E" job_lib.sh

# ── Б. код прогонов против кода мира ──
for k in 0 1 2 3; do tar xzf gha_out/child03_pilot_$k/runs.tar.gz -C "$T"; done
echo "файлов пилота: $(ls "$T/runs" | wc -l)" | tee -a "$OUT/dry.txt"
expect 0 "код: прогоны пилота сделаны нынешним кодом мира" check_runs_code "$T/runs" "$ROOT/$E"
cp -r "$E" "$T/e2"; echo "# правка" >> "$T/e2/evo04.py"
expect 1 "код: каталог с изменённым evo04.py — отказ" check_runs_code "$T/runs" "$T/e2"
mkdir -p "$T/r3"; for f in $(ls "$T/runs" | head -3); do cp "$T/runs/$f" "$T/r3/"; done
python3 - "$T/r3" <<'PY'
import glob, json, sys
f = sorted(glob.glob(sys.argv[1] + '/*.json'))[0]; j = json.load(open(f)); j['code'] = 'deadbeef0000'; json.dump(j, open(f, 'w'))
PY
expect 1 "код: один прогон с чужим кодом — отказ" check_runs_code "$T/r3" "$ROOT/$E"
mkdir -p "$T/empty"
expect 1 "код: пустой каталог прогонов — отказ" check_runs_code "$T/empty" "$ROOT/$E"

# ── В. суммы вывода ──
mkdir -p "$T/s"; echo '{"a": 1}' > "$T/s/a.json"; echo '{"b": 2}' > "$T/s/b.json"; echo '{"c": 3}' > "$T/s/c.json"
( OUT="$T/s"; print_sums "$T/s/a.json" "$T/s/b.json" ) >> "$OUT/dry_detail.log" 2>&1
expect 0 "суммы: неизменённые файлы сходятся" check_sums "$T/s/steps.txt" "$T/s/a.json" "$T/s/b.json"
echo '{"b": 3}' > "$T/s/b.json"
expect 1 "суммы: изменённый файл ловится" check_sums "$T/s/steps.txt" "$T/s/a.json" "$T/s/b.json"
expect 1 "суммы: файла нет в списке задания анализа — отказ" check_sums "$T/s/steps.txt" "$T/s/c.json"

# ── Г. разбиение теста на 10 частей ──
python3 - "$ROOT/$E" > "$OUT/partition.log" 2>&1 <<'PY' && cp=0 || cp=$?
import sys
sys.path.insert(0, sys.argv[1]); import run_child03 as R
parts = [R.jobs('test', k, 10, 'x')[0] for k in range(10)]; total = R.jobs('test', 0, 10, 'x')[1]
keys = [(t, a, s) for p in parts for t, a, s, _ in p]
assert total == 1980 and len(keys) == 1980 and len(set(keys)) == 1980, (total, len(keys))
assert all(len(p) == 198 for p in parts), [len(p) for p in parts]
assert {s for _, _, s in keys} == set(range(160, 180)) and len({t for t, _, _ in keys}) == 9 and len({a for _, a, _ in keys}) == 11
cells = {}
for k, p in enumerate(parts):
    for t, a, s, _ in p: cells.setdefault((t, a), {}).setdefault(k, []).append(s)
assert len(cells) == 99 and all(len(c) == 10 and all(len(v) == 2 for v in c.values()) for c in cells.values()), 'клетка делит сиды между частями не поровну'
nine = [R.jobs('test', k, 9, 'x')[0] for k in range(9)]
same9 = all(len({(t, a) for t, a, s, _ in p}) == 11 for p in nine)
print('10 частей по 198 прогонов; всего 1980 без повторов; каждая из 99 клеток (задача, ветвь) даёт по 2 сида в каждую часть')
print('для сравнения, при 9 частях каждая часть считала бы одни и те же 11 клеток на всех сидах:', same9)
PY
cat "$OUT/partition.log" | tee -a "$OUT/dry.txt"
if [ "$cp" = 0 ]; then ok=$((ok + 1)); echo "  ok  разбиение на 10 частей уравновешено" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  разбиение на 10 частей" | tee -a "$OUT/dry.txt"; fi

# ── Д. генераторы заданий ──
G="$T/g"; mkdir -p "$G/gha_par" "$G/gha_out"; export GIT_DIR="$ROOT/.git"
( cd "$G" && bash "$ROOT/$E/make_test_jobs.sh" "$REG" ) >> "$OUT/dry_detail.log" 2>&1 && c=0 || c=1
n=$(ls "$G/gha_par" | grep -c '^child03_test_[0-9]\.sh$'); syn=0; for f in "$G"/gha_par/child03_test_?.sh; do bash -n "$f" || syn=1; grep -q "REG=$REG" "$f" || syn=1; grep -q 'check_registered' "$f" || syn=1; grep -q 'N=10' "$f" || syn=1; done
if [ "$c" = 0 ] && [ "$n" = 10 ] && [ "$syn" = 0 ]; then ok=$((ok + 1)); echo "  ok  задания теста: 10 файлов, синтаксис верен, хеш подставлен" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  задания теста (код $c, файлов $n, синтаксис $syn)" | tee -a "$OUT/dry.txt"; fi
for k in 0 1 2 3 4 5 6 7 8; do mkdir -p "$G/gha_out/child03_test_$k"; echo "конец: 00:00:00" > "$G/gha_out/child03_test_$k/machine.txt"; done
( cd "$G" && bash "$ROOT/$E/make_analyze_job.sh" "$REG" ) >> "$OUT/dry_detail.log" 2>&1 && c=0 || c=1
if [ "$c" = 1 ] && [ ! -f "$G/gha_par/child03_test_analyze.sh" ]; then ok=$((ok + 1)); echo "  ok  задание анализа не создаётся, пока нет вывода десятой части" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  задание анализа создано без вывода десятой части" | tee -a "$OUT/dry.txt"; fi
mkdir -p "$G/gha_out/child03_test_9"; echo "конец: 00:00:00" > "$G/gha_out/child03_test_9/machine.txt"
( cd "$G" && bash "$ROOT/$E/make_analyze_job.sh" "$REG" ) >> "$OUT/dry_detail.log" 2>&1 && c=0 || c=1
f="$G/gha_par/child03_test_analyze.sh"
if [ "$c" = 0 ] && bash -n "$f" && grep -q "REG=$REG" "$f" && ! grep -q REG_HASH "$f" && grep -q 'evo04.py truth.py' "$f" && grep -q 'check_runs_code' "$f" && grep -q 'print_sums' "$f"; then ok=$((ok + 1)); echo "  ok  задание анализа: синтаксис верен, хеш подставлен, файлы мира в списке сверки, код прогонов и суммы вывода есть" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  задание анализа (код $c)" | tee -a "$OUT/dry.txt"; fi
( cd "$G" && bash "$ROOT/$E/make_report_job.sh" "$REG" ) >> "$OUT/dry_detail.log" 2>&1 && c=0 || c=1
if [ "$c" = 1 ]; then ok=$((ok + 1)); echo "  ok  задание отчёта не создаётся, пока нет вывода анализа" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  задание отчёта создано без вывода анализа" | tee -a "$OUT/dry.txt"; fi
mkdir -p "$G/gha_out/child03_test_analyze"; echo "конец: 00:00:00" > "$G/gha_out/child03_test_analyze/machine.txt"
( cd "$G" && bash "$ROOT/$E/make_report_job.sh" "$REG" ) >> "$OUT/dry_detail.log" 2>&1 && c=0 || c=1
f="$G/gha_par/child03_report.sh"
if [ "$c" = 0 ] && bash -n "$f" && grep -q "REG=$REG" "$f" && ! grep -q REG_HASH "$f" && grep -q 'check_sums' "$f"; then ok=$((ok + 1)); echo "  ok  задание отчёта: синтаксис верен, хеш подставлен, сверка сумм есть" | tee -a "$OUT/dry.txt"; else bad=$((bad + 1)); echo "  ОШИБКА  задание отчёта (код $c)" | tee -a "$OUT/dry.txt"; fi
unset GIT_DIR
git status --short -- "$E" | head -5 | tee -a "$OUT/dry.txt"
echo "сухой прогон обвязки: пройдено $ok, ошибок $bad" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
[ "$bad" = 0 ]
