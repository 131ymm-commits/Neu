#!/bin/bash
# КВ-1: повтор расчёта вклада изломов ReLU на других сетях.
# Почему: причина расхождения сноса с первой поправкой (изломы) найдена на одной сети и одной цели
# (gha_out/quant_checks3/, gha_out/quant_checks3b/). Независимая проверка заметки КВ-1 (07.12.2026, замечания № 13 и 17):
# без повтора на других сетях вывод нельзя называть установленным, а числа о знаке на второй сети взяты из заглушки.
# Что считается: сверка копии формул с довеском 3b; на трёх других сетях — Монте-Карло (замороженный рисунок активаций
# против настоящего, 20 000 пар, sigma = 0,01) и сверка формулы с ним; на 20 других сетях и 204 800 входах — знак и
# величина отношения вклада изломов к первой поправке, блоки по 256 входов.
# Мои ожидания до счёта — в journal/DECISIONS.md (запись 07.12.2026 о задании quant_checks3c) и в шапке скрипта.
# В сессии: только заглушка (--stub) — проверка цепочки, чисел из неё не беру.
# Это не опыт с вердиктом: предрегистрации нет, случайные необученные сети 8–16–16–1.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026.
# Вход: docs/2026-12-03_quantum_of_change_checks3c.py, gha_out/quant_checks3b/checks3b.json.
# Выход: checks3c.json, checks3c.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-03_quantum_of_change_checks3c.py
REF=gha_out/quant_checks3b/checks3b.json
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$PY" "$REF"
} | tee "$OUT/machine.txt"
T0=$(date +%s)
python3 "$PY" "$OUT/checks3c.json" "$REF" > "$OUT/checks3c.log" 2>&1 && c=0 || c=$?
echo "checks3c.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks3c.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
