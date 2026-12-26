#!/bin/bash
# ORBIT-01: разбор теста на раннере — один раз, на файлах регистрации. Вызов: bash jobs/test_an.sh <папка вывода>
# Шаги: сверка замороженных файлов -> служебные поля частей (белый список tools/raw_status.py) -> сверка хешей плана
#       и ядра частей с регистрацией -> разбор с порогом регистрации -> пересчёт вторым способом (numpy, scipy)
#       -> исход по правилам до данных и ставки -> чувствительность к порогу T ± 50 и к сиду 100000 (описание:
#       вердикты опыта выносит разбор с порогом регистрации на всех сидах).
# Вход: вывод частей gha_out/orbit01_test_p*/, config_test.json, params_test.json, bets.json.
# После первой ошибки остальные шаги не идут; код выхода 1. Отслеживаемых файлов задание не меняет.
set -euo pipefail
OUT="$(realpath "$1")"
ROOT="$(pwd)"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
# ORBIT_NO_PIP=1 — только для сухого прогона (checks_test_chain.py): пакеты не ставятся; ни один шаг от этого не отключается.
if [ -z "${ORBIT_NO_PIP:-}" ]; then python3 -m pip install -q numpy==2.5.3 scipy==1.18.1; fi
python3 -c "
import numpy, platform
try:
    import scipy; sv = scipy.__version__
except ImportError:
    sv = 'нет'
print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', sv)" | tee "$OUT/versions.txt"
DIRS=( "$ROOT"/gha_out/orbit01_test_p*/ )
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$D/frozen.json"
  sha256sum "$ROOT"/gha_out/orbit01_test_p*/runs_part*.json || true
} | tee "$OUT/machine.txt"
fail=0
step() {  # step <имя> <команда...>: код выхода — в steps.txt; после первой ошибки остальные шаги не идут
  local name="$1"; shift
  if [ "$fail" != 0 ]; then echo "$name: пропущен после ошибки" | tee -a "$OUT/steps.txt"; return 0; fi
  local t0; t0=$(date +%s)
  "$@" && c=0 || c=$?
  echo "$name: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
}
in_d() { ( cd "$D" && "$@" ); }
to_file() { local f="$1"; shift; "$@" > "$f"; }
step "сверка замороженных файлов" to_file "$OUT/frozen_check.txt" python3 "$D/make_frozen.py" "$D/frozen.json" --check
step "служебные поля частей" to_file "$OUT/raw_status.txt" python3 tools/raw_status.py "$ROOT"/gha_out/orbit01_test_p*/runs_part*.json
step "сверка хешей частей с регистрацией" to_file "$OUT/parts_check.txt" python3 "$D/parts_check.py" "$D/frozen.json" test "${DIRS[@]}"
step "разбор" in_d python3 analyze_orbit.py analyze config_test.json params_test.json "$OUT/test.json" "$OUT/test.md" "${DIRS[@]}"
step "пересчёт вторым способом" to_file "$OUT/recheck.json" in_d python3 recheck_orbit.py config_test.json params_test.json "$OUT/test.json" "${DIRS[@]}"
step "исход и ставки" in_d python3 outcome_orbit.py bets.json "$OUT/test.json" "$OUT/outcome.json" "$OUT/outcome.md"
for sh in -50 50; do
  tag="T$( [ "$sh" -lt 0 ] && echo m || echo p )${sh#-}"
  step "параметры при сдвиге порога $sh" in_d python3 sens_params.py params_test.json "$sh" "$OUT/params_$tag.json"
  step "разбор при сдвиге порога $sh" in_d python3 analyze_orbit.py analyze config_test.json "$OUT/params_$tag.json" "$OUT/test_$tag.json" "$OUT/test_$tag.md" "${DIRS[@]}"
  step "исход при сдвиге порога $sh" in_d python3 outcome_orbit.py bets.json "$OUT/test_$tag.json" "$OUT/outcome_$tag.json" "$OUT/outcome_$tag.md"
done
# сид 100000 считался заглушкой до регистрации (ERRORS № 367): те же проверки без него, описание
step "чувствительность без сида 100000" in_d python3 sens_seed.py config_test.json params_test.json 100000 "$OUT/test.json" "$OUT/sens_drop100000.json" "${DIRS[@]}"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
