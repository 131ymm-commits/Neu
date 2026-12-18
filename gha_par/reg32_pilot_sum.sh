#!/bin/bash
# REG32-01, сводка пилота (после всех 30 заданий сидов; пушится отдельно) (план — experiments/2026-12-16_REG32-01/README.md §5; задания сделаны генератором jobs/make_pilot.py).
# Пилот: сиды 90–99 в тест не входят; 1000000 шагов, H 210, λ голов 0,3 (ветви reg1, regshuf1, regb1 — 1,0), зерно мерных наборов 3240.
# Замок: файлы кода и проверок — как в коммите CODE. numpy закреплён (р1 № 19).
set -euo pipefail
OUT="$(realpath "$1")"; CODE=c5ec8e3667058c7119b14fe2890c12ab094cfbe0
pip install -q numpy==2.5.5
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
echo "замок: попытка $(date -u +%FT%TZ)" | tee "$OUT/lock.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
for f in kid/reg32.py kid/reg32_read.py kid/gru.py kid/kid2.py kid/subjects.py kid/probe32.py kid/tstat.py kid/construct_gru.py kid/test_reg32_r1.py kid/test_reg32_read_r1.py kid/test_reg32_boundary_r1.py kid/test_reg32_r2.py kid/test_reg32_read_r2.py kid/test_reg32_r3.py kid/test_reg32_read_r3.py experiments/2026-12-16_REG32-01/jobs/test_make_pilot_r3.py; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || { echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }
tail -1 "$OUT/selftest_read.txt"
for t in test_reg32_read_r1 test_reg32_boundary_r1 test_reg32_read_r2 test_reg32_read_r3; do python3 kid/$t.py > "$OUT/$t.txt" 2>&1 || { echo "проверка $t не прошла"; cat "$OUT/$t.txt"; exit 1; }; tail -1 "$OUT/$t.txt"; done
for s in 90 91 92 93 94 95 96 97 98 99; do for f in gha_out/reg32_p$s/runs/base_s$s.json gha_out/reg32_p$s/runs/reg_s$s.json gha_out/reg32_p$s/runs/regshuf_s$s.json gha_out/reg32_p$s/runs/regb_s$s.json gha_out/reg32_q$s/runs/base2_s$s.json gha_out/reg32_q$s/runs/think_s$s.json gha_out/reg32_q$s/runs/thinkpre_s$s.json gha_out/reg32_q$s/runs/endmark_s$s.json gha_out/reg32_l$s/runs/base3_s$s.json gha_out/reg32_l$s/runs/reg1_s$s.json gha_out/reg32_l$s/runs/regshuf1_s$s.json gha_out/reg32_l$s/runs/regb1_s$s.json; do [ -f "$f" ] || { echo "нет $f — задание остановлено"; exit 1; }; done; done
for s in 90 91 92 93 94 95 96 97 98 99; do for j in p q l; do echo "reg32_$j$s: $(grep -m1 'Model name' gha_out/reg32_$j$s/revision.txt || echo 'процессор не записан')"; done; done | tee "$OUT/machines.txt"  # р3 № 8: строка 11 — рядом с моделями процессоров заданий
python3 kid/reg32_read.py "$OUT/pilot_sum.json" gha_out/reg32_p90/runs gha_out/reg32_p91/runs gha_out/reg32_p92/runs gha_out/reg32_p93/runs gha_out/reg32_p94/runs gha_out/reg32_p95/runs gha_out/reg32_p96/runs gha_out/reg32_p97/runs gha_out/reg32_p98/runs gha_out/reg32_p99/runs gha_out/reg32_q90/runs gha_out/reg32_q91/runs gha_out/reg32_q92/runs gha_out/reg32_q93/runs gha_out/reg32_q94/runs gha_out/reg32_q95/runs gha_out/reg32_q96/runs gha_out/reg32_q97/runs gha_out/reg32_q98/runs gha_out/reg32_q99/runs gha_out/reg32_l90/runs gha_out/reg32_l91/runs gha_out/reg32_l92/runs gha_out/reg32_l93/runs gha_out/reg32_l94/runs gha_out/reg32_l95/runs gha_out/reg32_l96/runs gha_out/reg32_l97/runs gha_out/reg32_l98/runs gha_out/reg32_l99/runs --mseed 3240 | tee "$OUT/pilot_sum.txt"
