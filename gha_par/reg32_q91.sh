#!/bin/bash
# REG32-01, пилот, сид 91, задание B: ветви base2, think, thinkpre, endmark на одной машине (план — experiments/2026-12-16_REG32-01/README.md §5; задания сделаны генератором jobs/make_pilot.py).
# Пилот: сиды 90–99 в тест не входят; 1000000 шагов, H 210, λ голов 0,3 (ветви reg1, regshuf1, regb1 — 1,0), зерно мерных наборов 3240.
# Замок: файлы кода и проверок — как в коммите CODE. numpy закреплён (р1 № 19).
set -euo pipefail
OUT="$(realpath "$1")"; CODE=ea0939023aa00dc9715995464beb9040a05bdf0b
pip install -q numpy==2.5.5
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
echo "замок: попытка $(date -u +%FT%TZ)" | tee "$OUT/lock.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
for f in kid/reg32.py kid/reg32_read.py kid/gru.py kid/kid2.py kid/subjects.py kid/probe32.py kid/tstat.py kid/construct_gru.py kid/test_reg32_r1.py kid/test_reg32_read_r1.py kid/test_reg32_boundary_r1.py kid/test_reg32_r2.py kid/test_reg32_read_r2.py kid/test_reg32_r3.py kid/test_reg32_read_r3.py experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32.py --selftest > "$OUT/selftest.txt" 2>&1 || { echo "самопроверка не прошла"; cat "$OUT/selftest.txt"; exit 1; }
tail -1 "$OUT/selftest.txt"
python3 kid/test_reg32_r1.py > "$OUT/test_r1.txt" 2>&1 || { echo "проверка проверяющего (р1) не прошла"; cat "$OUT/test_r1.txt"; exit 1; }
tail -1 "$OUT/test_r1.txt"
python3 kid/test_reg32_r2.py > "$OUT/test_r2.txt" 2>&1 || { echo "проверка проверяющего (р2) не прошла"; cat "$OUT/test_r2.txt"; exit 1; }
tail -1 "$OUT/test_r2.txt"
python3 kid/test_reg32_r3.py > "$OUT/test_r3.txt" 2>&1 || { echo "проверка проверяющего (р3) не прошла"; cat "$OUT/test_r3.txt"; exit 1; }
tail -1 "$OUT/test_r3.txt"
date -u +"жизни с %H:%M:%S UTC"
pids=()
for arm in base2 think thinkpre endmark; do python3 kid/reg32.py "$OUT/runs" --arm $arm --seeds 91-91 --steps 1000000 --mseed 3240 > "$OUT/$arm.txt" 2>&1 & pids+=($!); done
rc=0; for p in "${pids[@]}"; do wait "$p" || rc=1; done
date -u +"конец %H:%M:%S UTC"
for arm in base2 think thinkpre endmark; do cat "$OUT/$arm.txt"; done
[ "$rc" -eq 0 ] || { echo "есть упавшая жизнь"; exit 1; }
