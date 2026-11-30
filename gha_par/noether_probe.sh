#!/bin/bash
# Проба внешнего счёта для ветки claude/cool-noether-5t2y40 (29.11.2026): машина, версии и сверка воспроизводимости между площадками.
# Пересчитывает шесть прогонов первого теста CHILD-01 (сиды 100–119; их результаты уже опубликованы в runs.tar.gz) тем же кодом
# и сравнивает с архивом всё, кроме времени счёта. Данные повтора CHILD-01R здесь не используются.
set -euo pipefail
OUT="$1"
E=experiments/2026-11-28_CHILD-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "ядер: $(nproc)"; free -m | sed -n '2p'; } | tee "$OUT/machine.txt"
W=$(mktemp -d); tar -xzf $E/runs.tar.gz -C "$W"
T0=$(date +%s)
for spec in "T1 FIX 100" "T3 ALT_50 107" "T6 NOISE_50 119" "T2 FINAL_25 111" "T4 ALT_6_N64 104" "T5 ALT_25_T20 115"; do
  set -- $spec; python3 $E/child01.py "$1" "$2" "$3" "$W/new" > /dev/null &
done
wait
T1=$(date +%s)
echo "шесть прогонов параллельно: $((T1 - T0)) с; конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
python3 - "$W" "$OUT/repro.json" <<'PY'
import json, os, sys
w, out = sys.argv[1], sys.argv[2]; res = {}
for fn in sorted(os.listdir(os.path.join(w, 'new'))):
    a = json.load(open(os.path.join(w, 'new', fn))); b = json.load(open(os.path.join(w, 'runs', fn)))
    sa, sb = a.pop('sec'), b.pop('sec')
    res[fn] = dict(same=(a == b), sec_runner=sa, sec_archive=sb, code=a.get('code'))
ok = len(res) == 6 and all(v['same'] for v in res.values())
json.dump(dict(runs=res, all_same=ok), open(out, 'w'), ensure_ascii=False, indent=1)
print('совпадение с архивом:', {k: v['same'] for k, v in res.items()}, '| всё совпало:', ok)
sys.exit(0 if ok else 1)
PY
