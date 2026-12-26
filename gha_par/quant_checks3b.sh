#!/bin/bash
# КВ-1: довесок к третьей расчётной проверке — порядок вклада изломов ReLU по sigma.
# Почему: в gha_out/quant_checks3/ (запуск 47756618936, код 1) из 32 внутренних проверок не прошла одна — мой прогноз
# «взвешенный сдвиг выхода растёт как sigma^2» (показатель 1,5–2,5): между sigma = 0,001 и 0,01 вышло 1,40, а вклад
# изломов в снос при цели «другая сеть» сменил знак. Причина расхождения — изломы — там же подтверждена (сеть с
# замороженным рисунком активаций расхождения не даёт). Здесь проверяется объяснение показателя и знака, придуманное
# после счёта: на конечном наборе входов к регулярной части порядка sigma^2 добавляется случайная порядка sigma^1,5.
# Считается без Монте-Карло: моменты распространяются по слоям (на втором слое — гауссово замыкание); сверка —
# с Монте-Карло третьей проверки на тех же 256 входах, затем 200 тысяч свежих входов и блоки по 256.
# В сессии: заглушка (--stub) и сверка формулы с Монте-Карло на 30 000 розыгрышей при размере заглушки
# (отношения 1,015, 0,999 и 1,009 при sigma = 0,001, 0,01 и 0,05).
# Это не опыт с вердиктом: предрегистрации нет, одна случайная необученная сеть 8–16–16–1.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026.
# Вход: docs/2026-12-03_quantum_of_change_checks3b.py, gha_out/quant_checks3/checks3.json.
# Выход: checks3b.json, checks3b.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-03_quantum_of_change_checks3b.py
MC=gha_out/quant_checks3/checks3.json
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$PY" "$MC"
} | tee "$OUT/machine.txt"
T0=$(date +%s)
python3 "$PY" "$OUT/checks3b.json" "$MC" > "$OUT/checks3b.log" 2>&1 && c=0 || c=$?
echo "checks3b.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks3b.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
