#!/bin/bash
# ORBIT-01: разбор пилота Б и расчёт мощности на раннере. Вызов: bash jobs/pilotB_an.sh <папка вывода> [<этап>]
# Второй аргумент — имя этапа повторного пилота Б по правилу «пол и потолок» (например pilotB_g500): вход тогда
# gha_out/orbit01_<этап>_p*/ и config_<этап>.json. Без него — первый пилот Б, как раньше.
# Шаги: порог «решено» по правилу наибольшего разрыва -> параметры разбора -> сводка пилота Б (описательно)
#       -> мощность той же функцией, что выносит вердикт -> параметры теста (порог, число сидов, какие проверки с вердиктом).
# Вход: вывод частей gha_out/orbit01_pilotB_p*/, config_pilotB.json, params_base.json.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
# ORBIT_POWER_STUB=1 — только для проверки цепочки в сессии (малое число повторов; такой вывод в PREREG не идёт).
set -euo pipefail
OUT="$(realpath "$1")"; STAGE="${2:-pilotB}"
ROOT="$(pwd)"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
if [ -z "${ORBIT_POWER_STUB:-}" ]; then python3 -m pip install -q numpy==2.5.3 scipy==1.18.1; fi
python3 -c "
import numpy, platform
try:
    import scipy; sv = scipy.__version__
except ImportError:
    sv = 'нет'
print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', sv)" | tee "$OUT/versions.txt"
DIRS=( "$ROOT"/gha_out/orbit01_"$STAGE"_p*/ )
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$D/analyze_orbit.py" "$D/power_orbit.py" "$D/make_params.py" "$D/pilot_summary.py" "$D/make_plan.py" \
            "$D/config_$STAGE.json" "$D/params_base.json"
  sha256sum "$ROOT"/gha_out/orbit01_"$STAGE"_p*/runs_part*.json || true
} | tee "$OUT/machine.txt"
fail=0
step() {  # step <имя> <команда...>: код выхода — в steps.txt; после первой ошибки остальные шаги не идут
  local name="$1"; shift
  if [ "$fail" != 0 ]; then echo "$name: пропущен после ошибки" | tee -a "$OUT/steps.txt"; return 0; fi
  local t0; t0=$(date +%s)
  ( cd "$D" && "$@" ) && c=0 || c=$?
  echo "$name: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
}
step "порог" python3 analyze_orbit.py threshold "config_$STAGE.json" "$OUT/threshold.json" "${DIRS[@]}"
step "параметры пилота" python3 make_params.py params_base.json "$OUT/threshold.json" - "$OUT/params_pilotB.json"
step "сводка пилота Б" python3 analyze_orbit.py analyze "config_$STAGE.json" "$OUT/params_pilotB.json" "$OUT/pilotB.json" "$OUT/pilotB.md" "${DIRS[@]}"
step "мощность" python3 power_orbit.py "$OUT/pilotB.json" "$OUT/params_pilotB.json" "$OUT/power.json" "$OUT/power.md" ${ORBIT_POWER_STUB:+--stub}
step "параметры теста" python3 make_params.py params_base.json "$OUT/threshold.json" "$OUT/power.json" "$OUT/params_test.json"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
