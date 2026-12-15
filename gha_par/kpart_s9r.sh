#!/bin/bash
# SOCIAL-3 (15.12.2026; слова автора: «Да, начинай опыт с партнёром»; вопрос — «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму»): повтор сида 9 — первое задание kpart_s9 остановилось на самопроверке на AMD EPYC 7763 до опыта (ERRORS № 424).
# Все 14 ветвей в одном задании (детство одно на сид), по 4 одновременно. Устройство и ожидания — docs/2026-12-15_kid_partner.md, регистрация cfe2b6e23d564d64b8fcbc9f6c4c8782d6cc20c8;
# исправление самопроверки — 3f613f2240ed68894451d317933efd0b56f6f8de (только kid/test_partner.py, п. 14: |ΔP| < 1e-6). Разведка, не тест. Код сверяется с регистрацией.
set -euo pipefail
OUT="$(realpath "$1")"; REG=cfe2b6e23d564d64b8fcbc9f6c4c8782d6cc20c8; FIX=3f613f2240ed68894451d317933efd0b56f6f8de
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" && git cat-file -e "$FIX^{commit}" || { echo "нет коммита регистрации $REG или исправления $FIX — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/partner.py kid/social.py kid/levels.py kid/kid2.py kid/dup.py kid/tstat.py kid/partner_read.py kid/partner_read_mutants.py kid/social_read.py kid/partner_ceiling.py kid/partner_pilot.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
if git diff --quiet "$FIX" -- kid/test_partner.py; then echo "kid/test_partner.py — как в исправлении $FIX" | tee -a "$OUT/lock.txt"; else echo "kid/test_partner.py ИЗМЕНЁН после исправления — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_partner.py | tee "$OUT/test_partner.txt"
export LAB_PAR=4 SOC_EVERY=10000
python3 kid/partner.py all 9 9 "$OUT"
