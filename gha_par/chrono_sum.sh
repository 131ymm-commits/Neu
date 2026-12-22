#!/bin/bash
# Волна chrono (KIDLAB-01; поиск апгрейдов 15.12, № 36): разбор на раннере после трёх заданий chrono_a, chrono_b, chrono_c.
# План — docs/2026-12-15_kid_chrono.md, коммит регистрации 90e1fa1d2d2460dd84eb248df8a2a600e5ed9048. Сводка и её самопроверка — как в регистрации.
set -euo pipefail
OUT="$(realpath "$1")"; REG=90e1fa1d2d2460dd84eb248df8a2a600e5ed9048
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
for f in kid/chrono_read.py kid/tstat.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — разбор остановлен" | tee -a "$OUT/lock.txt"; exit 1; fi
done
python3 tools/test_raw_status.py | tee "$OUT/test_raw_status.txt"
python3 tools/raw_status.py gha_out/chrono_a gha_out/chrono_b gha_out/chrono_c | tee "$OUT/raw_status.txt"
cat gha_out/chrono_a/lock.txt gha_out/chrono_b/lock.txt gha_out/chrono_c/lock.txt | tee "$OUT/jobs_lock.txt"
grep -h "Model name\|^numpy\|^LAB_DAY" gha_out/chrono_a/revision.txt gha_out/chrono_b/revision.txt gha_out/chrono_c/revision.txt | tee "$OUT/machines.txt"
[ "$(grep -h '^LAB_DAY' gha_out/chrono_a/revision.txt gha_out/chrono_b/revision.txt gha_out/chrono_c/revision.txt | sort -u)" = "LAB_DAY 10000" ] || { echo "LAB_DAY не 10000 у всех трёх заданий — разбор остановлен" | tee -a "$OUT/lock.txt"; exit 1; }
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/chrono_read.py --selftest | tee "$OUT/read_selftest.txt"
python3 kid/chrono_read.py gha_out/chrono_a gha_out/chrono_b gha_out/chrono_c --json "$OUT/chrono_sum.json" \
  --pilot gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c | tee "$OUT/chrono_sum.txt"
