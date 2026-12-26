#!/bin/bash
# ORBIT-01: сухой прогон цепочки теста на раннере — до регистрации. Вызов: bash jobs/dry_test.sh <папка вывода>
# 1) checks_analysis.py — цепочка разбора на искусственном выводе с подложенными эффектами, включая чтение исходов
#    и ставок (outcome_orbit.py, проверки А20–А24), условия-близнецы (А25, А26) и пересчёт вторым способом (numpy, scipy);
# 2) checks_test_chain.py — задания jobs/test_part.sh и jobs/test_an.sh на заглушках во временной копии репозитория:
#    сверка замороженных файлов, порядок шагов, коды выхода, остановка после ошибки, повтор байт в байт.
# 3) сверка с архивом: сегодняшний разбор на частях пилота Б (250 поколений, сиды 9500–9539, вне теста) обязан дать те же
#    threshold.json, pilotB.json и pilotB.md байт в байт, что записаны заданием orbit01_pilotB_g250_an (тем разбором считалась
#    мощность); пересчёт вторым способом на тех же настоящих частях обязан сойтись с разбором (код 0); шаги задания
#    разбора, идущие после пересчёта (outcome_orbit.py, sens_seed.py), обязаны дочитать настоящий разбор пилота Б (код 0) —
#    их вывод не сохраняется и не печатается: проверяется код выхода, а не числа.
# Проверяется код и обвязка, а не опыт: числа выдуманы или получены на счёте в шесть поколений; шаг 3 новых чисел не даёт.
# У каждой проверки в json записано, чем она может провалиться. Отслеживаемых файлов задание не меняет.
set -euo pipefail
OUT="$(realpath "$1")"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1
python3 -c "import numpy, scipy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  lscpu | grep 'Model name' || true
  sha256sum "$D"/*.py "$D"/jobs/*.sh "$D/params_base.json" "$D/bets.json" tools/raw_status.py
} | tee "$OUT/machine.txt"
TMP="$(mktemp -d)"
fail=0
T0=$(date +%s)
( cd "$D" && python3 checks_analysis.py "$TMP/an" ) > "$OUT/checks_analysis.log" 2>&1 && c=0 || c=$?
echo "checks_analysis.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
[ "$c" = 0 ] || fail=1
cat "$OUT/checks_analysis.log"
T0=$(date +%s)
python3 "$D/checks_test_chain.py" "$TMP/chain" > "$OUT/checks_test_chain.log" 2>&1 && c=0 || c=$?
echo "checks_test_chain.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
[ "$c" = 0 ] || fail=1
cat "$OUT/checks_test_chain.log"
# сверка с архивом пилота Б: тот же вход, те же команды, что в jobs/pilotB_an.sh
ARC=gha_out/orbit01_pilotB_g250_an
ROOT="$(pwd)"
PDIRS=( "$ROOT"/gha_out/orbit01_pilotB_g250_p*/ )
mkdir -p "$TMP/arc"
T0=$(date +%s)
(
  c=0
  ( cd "$D" && python3 analyze_orbit.py threshold config_pilotB_g250.json "$TMP/arc/threshold.json" "${PDIRS[@]}" ) || c=1
  ( cd "$D" && python3 analyze_orbit.py analyze config_pilotB_g250.json "$ROOT/$ARC/params_pilotB.json" "$TMP/arc/pilotB.json" "$TMP/arc/pilotB.md" "${PDIRS[@]}" ) || c=1
  for f in threshold.json pilotB.json pilotB.md; do
    if cmp -s "$TMP/arc/$f" "$ARC/$f"; then echo "$f: байт в байт равен архиву"; else echo "$f: НЕ равен архиву"; c=1; fi
  done
  sha256sum "$TMP/arc/threshold.json" "$TMP/arc/pilotB.json" "$TMP/arc/pilotB.md" "$ARC/threshold.json" "$ARC/pilotB.json" "$ARC/pilotB.md" || true
  ( cd "$D" && python3 recheck_orbit.py config_pilotB_g250.json "$ROOT/$ARC/params_pilotB.json" "$TMP/arc/pilotB.json" "${PDIRS[@]}" ) > "$OUT/recheck_pilotB.json" && rc=0 || rc=$?
  echo "пересчёт вторым способом на частях пилота Б: код $rc"
  [ "$rc" = 0 ] || c=1
  # вход «нет»: тот же пересчёт против разбора с порогом, сдвинутым на 50, обязан разойтись
  ( cd "$D" && python3 sens_params.py "$ROOT/$ARC/params_pilotB.json" 50 "$TMP/arc/params_shift.json" \
      && python3 analyze_orbit.py analyze config_pilotB_g250.json "$TMP/arc/params_shift.json" "$TMP/arc/shift.json" "$TMP/arc/shift.md" "${PDIRS[@]}" ) || c=1
  ( cd "$D" && python3 recheck_orbit.py config_pilotB_g250.json "$ROOT/$ARC/params_pilotB.json" "$TMP/arc/shift.json" "${PDIRS[@]}" ) > "$TMP/arc/recheck_shift.json" && rs=0 || rs=$?
  echo "пересчёт против разбора со сдвинутым порогом: код $rs (ожидается 1)"
  [ "$rs" = 1 ] || c=1
  # шаги задания разбора после пересчёта — на настоящем разборе пилота Б; вывод остаётся во временной папке
  ( cd "$D" && python3 outcome_orbit.py bets.json "$TMP/arc/pilotB.json" "$TMP/arc/outcome.json" "$TMP/arc/outcome.md" ) > "$TMP/arc/outcome.log" 2>&1 && ro=0 || ro=$?
  echo "чтение исхода на разборе пилота Б: код $ro (ожидается 0)"
  [ "$ro" = 0 ] || { c=1; tail -3 "$TMP/arc/outcome.log"; }
  ( cd "$D" && python3 sens_seed.py config_pilotB_g250.json "$ROOT/$ARC/params_pilotB.json" 9500 "$TMP/arc/pilotB.json" "$TMP/arc/sens.json" "${PDIRS[@]}" ) > "$TMP/arc/sens.log" 2>&1 && rq=0 || rq=$?
  echo "чувствительность к одному сиду на частях пилота Б, без сида 9500: код $rq (ожидается 0)"
  [ "$rq" = 0 ] || { c=1; tail -3 "$TMP/arc/sens.log"; }
  python3 -c "
import json, sys
a = json.load(open(sys.argv[1], encoding='utf-8')); b = json.load(open(sys.argv[2], encoding='utf-8'))
print('пересчёт на архиве: сверено ключей', a['compared'], 'расхождений', len(a['mismatches']))
print('пересчёт против сдвинутого порога: расхождений', len(b['mismatches']))" "$OUT/recheck_pilotB.json" "$TMP/arc/recheck_shift.json" || c=1
  exit "$c"
) > "$OUT/archive_check.log" 2>&1 && c=0 || c=$?
echo "сверка с архивом пилота Б: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
[ "$c" = 0 ] || fail=1
cat "$OUT/archive_check.log"
# в вывод идут итоги проверок; искусственные части и разборы заглушек не сохраняются
cp "$TMP/an/checks_analysis.json" "$OUT/" 2>/dev/null || true
cp "$TMP/chain/checks_test_chain.json" "$OUT/" 2>/dev/null || true
rm -rf "$TMP"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
