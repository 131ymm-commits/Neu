#!/bin/bash
# OCSHUF-01: сухой прогон цепочки теста на раннере до регистрации (PREPROMPT ред. 4, §3 шаг 6; совет 84, п. 10).
# Заглушка размера теста (9 голов с метками HEADS_TEST, 3000 + 3297 задач) — во временном каталоге, не в checkout. Шаги:
# тесты; разбор B = 200, R = 20 на всех ядрах (замер времени того же размера; оценка для B = 4000 — ×20, запас до предела шага
# 340 мин — не меньше чем вдвое); повтор с тем же файлом повторов (продолжение с места: тот же итог без пересчёта); независимый
# повтор с новым файлом (детерминизм); заглушка без одной головы (ожидается СТОП, код ≠ 0). Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCSHUF-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
STUB=$(mktemp -d)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $CORES"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return 0; }
step "тесты на заглушках" bash -c "python3 $E/test_ocshuf.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "заглушка полная" python3 $E/dry_ocshuf.py "$STUB/full" 3000 3297
step "заглушка без головы" python3 $E/dry_ocshuf.py "$STUB/drop" 3000 3297 --drop-head
step "разбор B=200 (замер)" bash -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry1.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps1.jsonl' | tee '$OUT/dry1.log'"
step "повтор с тем же файлом повторов" bash -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry1b.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps1.jsonl' | tee '$OUT/dry1b.log'"
step "независимый повтор" bash -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry2.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps2.jsonl' | tee '$OUT/dry2.log'"
step "заглушка без головы — ждём СТОП" bash -c "! python3 $E/ocshuf.py '$STUB/drop' '$STUB/drop.json' --B 2 --R 2 --workers 1 > '$OUT/drop.log' 2>&1 && grep -q 'СТОП' '$OUT/drop.log'"
python3 - "$OUT" "$STUB/reps1.jsonl" <<'PY' | tee "$OUT/dry_summary.txt"
import json, sys
o, rf = sys.argv[1], sys.argv[2]
a, b, c = (json.load(open(f'{o}/{n}.json', encoding='utf-8')) for n in ('dry1', 'dry1b', 'dry2'))
for x in (a, b, c):
    x.pop('seconds', None)
same_resume = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
same_indep = json.dumps(a, sort_keys=True) == json.dumps(c, sort_keys=True)
rows = sum(1 for _ in open(rf, encoding='utf-8'))
sec = json.load(open(f'{o}/dry1.json', encoding='utf-8'))['seconds']
est = sec * 20 / 60
print(f'продолжение с места: итог тот же — {same_resume}; строк повторов после двух запусков {rows} (ждём 200)')
print(f'детерминизм (независимый повтор): {"одинаково" if same_indep else "РАЗЛИЧАЮТСЯ"}')
print(f'замер: B = 200 — {sec} с; оценка для B = 4000 — {est:.0f} мин; запас до 340 мин — {340 / max(est, 1e-9):.1f} раза (нужно ≥ 2)')
print(f"вердикт на заглушке «свои навыки»: {a['D7']['verdict']} (D₇ {a['point']['D7']:+.4f})")
PY
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
rm -rf "$STUB"
