#!/bin/bash
# ORBIT-01: общая часть заданий счёта. Вызов: bash jobs/run_part.sh <этап> <часть> <всего частей> <папка вывода>
# Считает часть плана experiments/2026-12-07_ORBIT-01/plan_<этап>.json в четыре процесса.
# Пишет только в папку вывода: runs_part<i>of<k>.json, versions.txt, machine.txt, steps.txt.
set -euo pipefail
STAGE="$1"; PART="$2"; K="$3"
OUT="$(realpath "$4")"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "этап $STAGE, часть $PART из $K"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$D/orbit_core.py" "$D/run_orbit.py" "$D/make_plan.py" "$D/config_$STAGE.json" "$D/plan_$STAGE.json"
} | tee "$OUT/machine.txt"
# план в репозитории должен совпадать с планом, построенным из настроек на раннере
python3 "$D/make_plan.py" "$D/config_$STAGE.json" "$OUT/plan_rebuilt.json" > /dev/null
if ! cmp -s "$D/plan_$STAGE.json" "$OUT/plan_rebuilt.json"; then
  echo "план в репозитории не совпал с построенным из настроек" | tee -a "$OUT/steps.txt"
  exit 1
fi
rm -f "$OUT/plan_rebuilt.json"
T0=$(date +%s)
( cd "$D" && python3 run_orbit.py "plan_$STAGE.json" "$OUT" --part "$PART/$K" --workers 4 ) && c=0 || c=$?
echo "run_orbit.py $STAGE $PART/$K: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
# Части одного этапа кончают почти одновременно; чтобы их коммиты результатов не столкнулись в одной ветке
# (у workflow 6 попыток пуша), каждая часть ждёт свой номер × 15 с. На счёт это не влияет.
sleep $(( 10#$PART * 15 ))
exit "$c"
