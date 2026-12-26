#!/bin/bash
# ORBIT-01 (КВ-2), сухой прогон цепочки на раннере: проверки кода до пилота и до регистрации.
# Что проверяется (у каждой проверки в checks.json записано, чем она может провалиться): динамика маятника против
# gymnasium Pendulum-v1 шаг в шаг; контроли правды (ручной регулятор против заведомо плохих); знак шага поиска у пяти
# правил мутации; преобразования симметрии не меняют функцию сети; точные тождества у ковариантных правил и их
# нарушение у мутантов; детерминизм; продолжение с места, пустая часть, ошибка прогона, расходимость; сводка
# tools/raw_status.py. Это проверка кода на малых размерах, не пилот: чисел о задаче не даёт.
# В сессии те же проверки шли как отладка (14 из 14); числа для регистрации — только из этого вывода.
# Место счёта — сторонняя площадка по правилу автора 15.11.2026 и 29.11.2026.
# Вход: experiments/2026-12-07_ORBIT-01/{orbit_core,run_orbit,make_plan,checks_orbit}.py, tools/raw_status.py.
# Выход: checks.json, checks.log, versions.txt, machine.txt, steps.txt и малые папки сухого прогона.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
OUT="$(realpath "$1")"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3 gymnasium==1.0.0
python3 -c "import numpy, gymnasium, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'gymnasium', gymnasium.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"
  lscpu | grep 'Model name' || true
  sha256sum "$D/orbit_core.py" "$D/run_orbit.py" "$D/make_plan.py" "$D/checks_orbit.py" tools/raw_status.py
} | tee "$OUT/machine.txt"
T0=$(date +%s)
( cd "$D" && python3 checks_orbit.py "$OUT" --require-gym ) > "$OUT/checks.log" 2>&1 && c=0 || c=$?
echo "checks_orbit.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks.log"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
