#!/bin/bash
# OCSHUF-01: пилот 4 и сухой прогон на окончательном коде (до регистрации; PREPROMPT ред. 4, §1 и §3 шаг 6). После пилота 3:
# условие повышения C-086 — «больше» у D₇ и у D₇′ = ИОИ(MEAN-SHUF₇) − ИОИ(LR-AGREE₇) (вместо порога по D_mean).
# Прочие правки проверки изменённого кода (ONE_BEST_IDACC, чтение ΔT, доля ΔC, ключ повторов, pipefail) — как в пилоте 3.
# Шаги: тесты на заглушках; пилот (ответы пилота OCCOR-01, в тест не входят; B = 400, R = 20, все ядра — как тест); числа PREREG
# (мощность, совместная вероятность «больше» у D₇ и D₇′, порог «разницы нет», время на тех же ядрах); сухой прогон на заглушке
# размера теста: замер, продолжение с места после оборванной строки, независимый повтор, СТОП без головы. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCSHUF-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
STUB=$(mktemp -d)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $CORES"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "sha256 пилота: $(sha256sum experiments/2026-11-14_OCCOR-01/pilot/out/answers.json | cut -c1-16)"; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "тесты на заглушках" bash -c "python3 $E/test_ocshuf.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "пилот B=400 R=20" bash -o pipefail -c "python3 $E/ocshuf.py experiments/2026-11-14_OCCOR-01/pilot/out '$OUT/pilot.json' --B 400 --R 20 --workers $CORES --reps '$STUB/reps_pilot.jsonl' | tee '$OUT/pilot.log'"
step "числа PREREG" bash -o pipefail -c "cd $E && python3 prereg_numbers_ocshuf.py '$OUT/pilot.json' ../2026-11-14_OCCOR-01/run/out ../2026-11-14_OCMIX-01/run/out '$OUT/numbers.json' --cores $CORES | tee '$OUT/prereg_numbers.log'"
step "заглушка полная" python3 $E/dry_ocshuf.py "$STUB/full" 3000 3297
step "заглушка без головы" python3 $E/dry_ocshuf.py "$STUB/drop" 3000 3297 --drop-head
step "разбор B=200 (замер на заглушке)" bash -o pipefail -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry1.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps1.jsonl' | tee '$OUT/dry1.log'"
python3 - "$STUB/reps1.jsonl" <<'PY'
import sys
p = sys.argv[1]
ln = open(p, encoding='utf-8').read().splitlines()
open(p, 'w', encoding='utf-8').write('\n'.join(ln[:150]) + '\n' + ln[150][:len(ln[150]) // 2])
print(f'файл повторов оборван: оставлено 150 целых строк и половина 151-й')
PY
step "продолжение после оборванной строки" bash -o pipefail -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry1b.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps1.jsonl' | tee '$OUT/dry1b.log'"
step "независимый повтор" bash -o pipefail -c "python3 $E/ocshuf.py '$STUB/full' '$OUT/dry2.json' --B 200 --R 20 --workers $CORES --reps '$STUB/reps2.jsonl' | tee '$OUT/dry2.log'"
step "заглушка без головы — ждём СТОП" bash -c "! python3 $E/ocshuf.py '$STUB/drop' '$STUB/drop.json' --B 2 --R 2 --workers 1 > '$OUT/drop.log' 2>&1 && grep -q 'СТОП' '$OUT/drop.log'"
python3 - "$OUT" <<'PY' | tee "$OUT/dry_summary.txt"
import json, sys
o = sys.argv[1]
a, b, c = (json.load(open(f'{o}/{n}.json', encoding='utf-8')) for n in ('dry1', 'dry1b', 'dry2'))
bad = b.get('reps_bad_lines')
for x in (a, b, c):
    for k in ('seconds', 'reps_bad_lines'):
        x.pop(k, None)
print(f'продолжение после оборванной строки: итог тот же — {json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)}; битых строк пропущено {bad} (ждём 1)')
print(f'детерминизм (независимый повтор): {"одинаково" if json.dumps(a, sort_keys=True) == json.dumps(c, sort_keys=True) else "РАЗЛИЧАЮТСЯ"}')
print(f"вердикт на заглушке «свои навыки»: {a['D7']['verdict']} (D₇ {a['point']['D7']:+.4f}); D_mean {a['point']['D_mean']:+.4f}, "
      f"D₇′ {a['point']['D7p']:+.4f} → {a['D7p']['verdict']}, повышение {a['promote_ok']}; чтение ΔT: {a['reading_dT']}")
PY
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
rm -rf "$STUB"
