#!/bin/bash
# ORBIT-01: разбор пилота А на раннере и выбор настроек по правилу, записанному до пилота.
# Вызов: bash jobs/pilot_sum.sh <папка вывода> <круг>   (круг 1 — пилот А; 2 — пилот А и продление А2; 3 — ещё и А3)
# Вход: вывод частей gha_out/orbit01_pilotA*_p*/, настройки config_pilotA*.json.
# Выход: сводки по кругам (json и md), chosen.json (выбор по правилу), config продления, если лучший набор на краю сетки.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"; ROUND="$2"
ROOT="$(pwd)"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  lscpu | grep 'Model name' || true
  sha256sum "$D/pilot_summary.py" "$D/choose_hp.py" "$D/make_plan.py"
} | tee "$OUT/machine.txt"
SUMS=()
fail=0
for k in $(seq 1 "$ROUND"); do
  if [ "$k" = 1 ]; then stage=pilotA; else stage="pilotA$k"; fi
  DIRS=( "$ROOT"/gha_out/orbit01_"$stage"_p*/ )
  FILES=( "$ROOT"/gha_out/orbit01_"$stage"_p*/runs_part*.json )
  sha256sum "$D/config_$stage.json" "${FILES[@]}" >> "$OUT/machine.txt" || true
  ( cd "$D" && python3 pilot_summary.py "config_$stage.json" "$OUT/${stage}_summary.json" "$OUT/${stage}_summary.md" "${DIRS[@]}" ) && c=0 || c=$?
  echo "pilot_summary.py $stage: код $c" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
  SUMS+=( "$OUT/${stage}_summary.json" )
done
if [ "$fail" = 0 ]; then
  ( cd "$D" && python3 choose_hp.py "$OUT/chosen.json" "$OUT/config_pilotA$((ROUND + 1)).json" "${SUMS[@]}" ) && c=0 || c=$?
  echo "choose_hp.py: код $c" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
fi
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
