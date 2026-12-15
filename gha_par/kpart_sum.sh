#!/bin/bash
# SOCIAL-3, сводка (15.12.2026; слова автора: «Да, начинай опыт с партнёром»): сиды 0–11, 14 ветвей; потолок по информации; исходы ожиданий.
# Сиды 0, 2, 4, 8, 9 — из повторов kpart_s<сид>r (первые задания остановились на самопроверке до опыта, ERRORS № 424; исправление 3f613f2240ed68894451d317933efd0b56f6f8de).
# Устройство и ожидания — docs/2026-12-15_kid_partner.md, коммит регистрации cfe2b6e23d564d64b8fcbc9f6c4c8782d6cc20c8 (до запуска). Код сверяется с регистрацией.
set -euo pipefail
OUT="$(realpath "$1")"; REG=cfe2b6e23d564d64b8fcbc9f6c4c8782d6cc20c8; FIX=3f613f2240ed68894451d317933efd0b56f6f8de
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/partner.py kid/social.py kid/levels.py kid/kid2.py kid/dup.py kid/tstat.py kid/partner_read.py kid/partner_read_mutants.py kid/social_read.py kid/partner_ceiling.py kid/partner_pilot.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
if git diff --quiet "$FIX" -- kid/test_partner.py; then echo "kid/test_partner.py — как в исправлении $FIX" | tee -a "$OUT/lock.txt"; else echo "kid/test_partner.py ИЗМЕНЁН после исправления — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 tools/raw_status.py gha_out/kpart_s0r gha_out/kpart_s1 gha_out/kpart_s2r gha_out/kpart_s3 gha_out/kpart_s4r gha_out/kpart_s5 gha_out/kpart_s6 gha_out/kpart_s7 gha_out/kpart_s8r gha_out/kpart_s9r gha_out/kpart_s10 gha_out/kpart_s11  | tail -3 | tee "$OUT/raw_status.txt"
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 kid/partner_read.py --selftest | tee "$OUT/selftest.txt"
# мутанты сводки здесь не гоняются: код сводки заперт по регистрации, а мутанты к нему посчитаны в gha_out/kpartd2 — сверка, что код тот же
KD2=$(grep -E '^[0-9a-f]{40}$' gha_out/kpartd2/revision.txt)
if git diff --quiet "$KD2" "$REG" -- kid/partner_read.py kid/partner_read_mutants.py; then echo "сводка и мутанты — как в задании проверки $KD2" | tee -a "$OUT/lock.txt"; else echo "сводка ИЗМЕНЕНА после задания проверки $KD2 — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
python3 kid/partner_ceiling.py --selftest | tee "$OUT/ceiling_selftest.txt"
python3 kid/partner_ceiling.py "$OUT/ceiling.json" 300 | tee "$OUT/ceiling.txt"
python3 -c "import json,sys; a=json.load(open('$OUT/ceiling.json'))['ceiling']; b=json.load(open('gha_out/kpartd/ceiling.json'))['ceiling']; print('потолок совпал с сухим прогоном' if a == b else 'ПОТОЛОК РАСХОДИТСЯ с сухим прогоном')" | tee -a "$OUT/ceiling.txt"
python3 kid/partner_pilot.py gha_out/kpart_s0r gha_out/kpart_s1 gha_out/kpart_s2r gha_out/kpart_s3 gha_out/kpart_s4r gha_out/kpart_s5 gha_out/kpart_s6 gha_out/kpart_s7 gha_out/kpart_s8r gha_out/kpart_s9r gha_out/kpart_s10 gha_out/kpart_s11  | sed -n '/Проверки цепочки/,$p' | tee "$OUT/checks.txt"
python3 kid/partner_read.py gha_out/kpart_s0r gha_out/kpart_s1 gha_out/kpart_s2r gha_out/kpart_s3 gha_out/kpart_s4r gha_out/kpart_s5 gha_out/kpart_s6 gha_out/kpart_s7 gha_out/kpart_s8r gha_out/kpart_s9r gha_out/kpart_s10 gha_out/kpart_s11  --ceiling "$OUT/ceiling.json" --json "$OUT/partner_sum.json" | tee "$OUT/partner_sum.txt"
