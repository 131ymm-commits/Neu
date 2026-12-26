#!/bin/bash
# «Квант изменения» (docs/2026-12-03_quantum_of_change.md): расчётные проверки формул и точные перечисления на раннере GitHub Actions.
# Это не опыт с вердиктом: предрегистрации нет, гипотез о статье и о больших моделях задание не проверяет (игрушки и арифметика).
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026; в сессии скрипт шёл только на заглушке (--stub).
# Вход: docs/2026-12-03_quantum_of_change_checks.py. Выход: checks.json, checks.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-03_quantum_of_change_checks.py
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
python3 "$PY" "$OUT/checks.json" > "$OUT/checks.log" 2>&1 && c=0 || c=$?
echo "checks.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
