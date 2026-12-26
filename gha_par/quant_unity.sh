#!/bin/bash
# КВ-6 «единство квантов изменения» (слова автора 07.12.2026: «…а может вот эти разные кванты изменений по сути есть
# что то единое. Попробуй опять же симетрии попробуй превратить их друг в друга. Или найти нечто что их объединяет.»).
# Расчётная проверка формул заметки docs/2026-12-07_quanta_unity.md на трёх малых обученных сетях (одна и та же
# постановка, три набора случайных чисел). Это не опыт с вердиктом: предрегистрации нет.
# Что считается (docs/2026-12-07_quanta_unity_checks.py, группы П1–П10): вес и направление при смене базиса потока;
# токен как правка ранга один; добавка к активациям и токен препромпта как сдвиг порогов; перевороты битов float32
# в точках орбиты масштаба 2^m; матрица Фишера и направления симметрий; таблица «уровень × преобразование»;
# все уровни в натах на одной оси; естественный шаг и оценщик; ранг шага по документу; доля шага вдоль симметрий.
# У каждой группы есть вход, на котором проверка обязана ответить «нет» (мутант).
# Мои ожидания до счёта — docs/2026-12-07_quanta_unity.md §2 (коммит 7bb756e6) и journal/DECISIONS.md (запись о задании).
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
