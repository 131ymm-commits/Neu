#!/bin/bash
# ORBIT-01: разбор пилота А на раннере и выбор настроек по правилу, записанному до пилота.
# Вызов: bash jobs/pilot_sum.sh <папка вывода> <круг> [<этап>]   (круг 1 — пилот А; 2 — пилот А и продление А2; 3 — ещё и А3)
# Вход: вывод частей gha_out/orbit01_pilotA*_p*/, настройки config_pilotA*.json.
# Третий аргумент — имя этапа повторного пилота А по правилу «пол и потолок» (например pilotA_g500): тогда круг 1 читает
# gha_out/orbit01_<этап>_p*/ и config_<этап>.json, круг k — gha_out/orbit01_<этап>_r<k>_p*/ и config_<этап>_r<k>.json.
# Без третьего аргумента задание работает как раньше (первый пилот А).
# Выход: сводки по кругам (json и md), chosen.json (выбор по правилу), config продления, если лучший набор на краю сетки.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"; ROUND="$2"; BASE="${3:-pilotA}"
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
  # Пилот А пересчитан с исправленным ядром под именами orbit01_pilotA_v2_pNN (ERRORS № 361). Первый счёт
  # (orbit01_pilotA_pNN, два прогона упали с ошибкой) в сводку и в выбор настроек не входит.
  if [ "$BASE" = pilotA ]; then
    if [ "$k" = 1 ]; then stage=pilotA; tag=pilotA_v2; else stage="pilotA$k"; tag="pilotA$k"; fi
  else
    if [ "$k" = 1 ]; then stage="$BASE"; else stage="${BASE}_r$k"; fi
    tag="$stage"
  fi
  DIRS=( "$ROOT"/gha_out/orbit01_"$tag"_p*/ )
  FILES=( "$ROOT"/gha_out/orbit01_"$tag"_p*/runs_part*.json )
  sha256sum "$D/config_$stage.json" "${FILES[@]}" >> "$OUT/machine.txt" || true
  ( cd "$D" && python3 pilot_summary.py "config_$stage.json" "$OUT/${stage}_summary.json" "$OUT/${stage}_summary.md" "${DIRS[@]}" ) && c=0 || c=$?
  echo "pilot_summary.py $stage: код $c" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
  SUMS+=( "$OUT/${stage}_summary.json" )
done
if [ "$fail" = 0 ]; then
  if [ "$BASE" = pilotA ]; then
    ( cd "$D" && python3 choose_hp.py "$OUT/chosen.json" "$OUT/config_pilotA$((ROUND + 1)).json" "${SUMS[@]}" ) && c=0 || c=$?
  else
    ( cd "$D" && ORBIT_STAGE_PREFIX="${BASE}_r" python3 choose_hp.py "$OUT/chosen.json" \
        "$OUT/config_${BASE}_r$((ROUND + 1)).json" "${SUMS[@]}" ) && c=0 || c=$?
  fi
  echo "choose_hp.py: код $c" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
fi
# Описательная сверка первого счёта пилота А с повторным: изменила ли правка ядра что-нибудь, кроме прогонов
# с переполнением. На выбор настроек не влияет; наград не печатает.
if [ "$BASE" = pilotA ]; then
  ( cd "$D" && python3 compare_cores.py "$OUT/core_compare.json" "$ROOT"/gha_out/orbit01_pilotA_p*/ -- \
      "$ROOT"/gha_out/orbit01_pilotA_v2_p*/ ) && c=0 || c=$?
  echo "compare_cores.py: код $c (описательная сверка, на итог задания не влияет)" | tee -a "$OUT/steps.txt"
fi
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
