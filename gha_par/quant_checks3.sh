#!/bin/bash
# КВ-1 (слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): третья расчётная проверка к заметке «регулятор силы мутаций».
# Считает то, что вторая проверка (gha_out/quant_checks2b/) оставила без счёта (опись docs/PROPOSALS_INVENTORY.md, КВ-1):
#   I  — шаг с покоординатным масштабом (Adam): порядок сдвига Q по шагу, накопление по числу шагов, знак на 20 сетях;
#   J  — квадрат шага ES: E[|g_in|^2 - |g_out|^2] = (1 + 1/N) D + |grad R|^2 (n_in - n_out) / N;
#   K  — разброс шума оценки ES вдоль орбиты при разных sigma;
#   L  — множитель инерции (1 + beta) / (1 - beta); L2 — тот же множитель при шуме батчей (к шуму не относится);
#   M  — «безопасные мутации» SM-G-SUM и SM-G-SO (Lehman и др. 2017): таблица 3 x 2 — полная матрица, блоки по группам
#        симметрии, диагональ; с корнем и без (спор с третьим арбитром о причине нарушения ковариантности);
#   N  — причина расхождения сноса при цели «другая сеть»: замороженный рисунок активаций против настоящей сети.
# Это не опыт с вердиктом: предрегистрации нет, одна случайная необученная сеть 8–16–16–1 (в блоке I — ещё 20 таких же).
# У каждой из 32 внутренних проверок в json записано, чем она может провалиться (ключ checks_can_fail_by).
# Сверка с архивом: G1, G2, G0 первой проверки (gha_out/quant_checks/checks.json) должны совпасть до 1e-9.
# В сессии скрипт шёл только на заглушке (--stub). Первый вариант на заглушке не прошёл 3 проверки из 20:
#   в блоке M условие endswith("root") совпадало и для вариантов «без корня» (ошибка скрипта);
#   в блоке L окно было длиннее времени, за которое меняется градиент (ошибка постановки проверки). Обе исправлены,
#   запись — journal/ERRORS.md.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026.
# Вход: docs/2026-12-03_quantum_of_change_checks3.py. Выход: checks3.json, checks3.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-03_quantum_of_change_checks3.py
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$PY" gha_out/quant_checks/checks.json
} | tee "$OUT/machine.txt"
T0=$(date +%s)
python3 "$PY" "$OUT/checks3.json" > "$OUT/checks3.log" 2>&1 && c=0 || c=$?
echo "checks3.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks3.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
