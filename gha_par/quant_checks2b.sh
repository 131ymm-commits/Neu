#!/bin/bash
# «Квант изменения» (docs/2026-12-03_quantum_of_change.md, §4.2): вторая расчётная проверка — движение вдоль орбиты масштаба. Повтор.
# Проверяет выводы, дописанные после независимой проверки и арбитра: градиент батча ортогонален орбите; шаг спуска и Q;
# покоординатный масштаб шага; затухание весов; шум оценки ES вдоль орбиты; снос от сглаживания; изотропный шум;
# ковариантность мутаций с делением на чувствительность (Lehman и др. 2017).
# Почему повтор: первый прогон (gha_out/quant_checks2/, запуск 47180738812) кончился кодом 1 — из 18 внутренних проверок
# не прошла одна: сверка ручного градиента с конечными разностями (ошибка 2,2e-4 при пороге 1e-5). Здесь та же сверка
# разделена на координаты без пересечения изломов ReLU и с пересечением; остальные расчёты не менялись.
# Это не опыт с вердиктом: предрегистрации нет, игрушечная сеть 8–16–16–1. Сверка с архивом: G1, G2, G0 первой проверки
# (gha_out/quant_checks/checks.json) должны совпасть до 1e-9.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026; в сессии скрипт шёл только на заглушке (--stub).
# Вход: docs/2026-12-03_quantum_of_change_checks2.py. Выход: checks2.json, checks2.log, versions.txt, machine.txt, steps.txt.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
PY=docs/2026-12-03_quantum_of_change_checks2.py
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
python3 "$PY" "$OUT/checks2.json" > "$OUT/checks2.log" 2>&1 && c=0 || c=$?
echo "checks2.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks2.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
