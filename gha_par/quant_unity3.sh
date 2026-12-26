#!/bin/bash
# КВ-6 «единство квантов изменения» (слова автора 07.12.2026: «…а может вот эти разные кванты изменений по сути есть
# что то единое. Попробуй опять же симетрии попробуй превратить их друг в друга. Или найти нечто что их объединяет.»).
# Третий счёт расчётной проверки формул заметки docs/2026-12-07_quanta_unity.md на трёх малых обученных сетях.
# Первый счёт (gha_out/quant_unity/, код 1) не прошёл по четырём обязательным проверкам, второй (gha_out/quant_unity2/,
# код 1) — по одной (П2в: точный ноль сравнивался между счётами на пакетах разного состава), оба раза из-за постановки
# проверок: journal/ERRORS.md № 362 с дополнением. Оба вывода остаются в репозитории; числа заметки — из этого счёта.
# Сети те же (те же случайные числа, 400 шагов обучения); правки проверок перечислены в шапке скрипта.
# Это не опыт с вердиктом: предрегистрации нет. Пороги этого счёта выбраны после первых двух выводов (пост-хок к ним).
# В сессии: только заглушка (--stub, малая сеть) — отладка цепочки; чисел из неё в заметку не беру.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026.
# Выход: unity_checks.json, unity_checks.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-07_quanta_unity_checks.py
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$PY"
} | tee "$OUT/machine.txt"
T0=$(date +%s)
python3 "$PY" "$OUT/unity_checks.json" --nets 3 > "$OUT/unity_checks.log" 2>&1 && c=0 || c=$?
echo "quanta_unity_checks.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/unity_checks.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
