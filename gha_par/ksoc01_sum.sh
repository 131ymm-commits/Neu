#!/bin/bash
# SOCIAL-01 — вердикт теста (H1, H1b, H2, H3, H4) по сидам 100–111; предрегистрация — docs/2026-12-14_kid_social.md, раздел «SOCIAL-01», коммит регистрации 530e038ca6aefb09239243b83f945589626b6c38.
# Папка ветви — ksoc01_<ветвь>_r, если был повтор после сбоя (правило сбоя в предрегистрации), иначе ksoc01_<ветвь>.
set -euo pipefail
OUT="$(realpath "$1")"; REG=530e038ca6aefb09239243b83f945589626b6c38
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/social.py kid/kid2.py kid/gru.py kid/tstat.py kid/social_read.py kid/social01_test.py kid/social01_mutants.py kid/test_social.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
python3 kid/tstat.py | tee "$OUT/tstat.txt"
python3 tools/test_raw_status.py | tee "$OUT/test_raw_status.txt"
python3 kid/social01_test.py --selftest | tee "$OUT/selftest.txt"
python3 kid/social01_mutants.py | tee "$OUT/mutants.txt"
D=""; for a in talk10 cut10 shuffle10 solo; do if [ -d "gha_out/ksoc01_${a}_r" ]; then D="$D gha_out/ksoc01_${a}_r"; else D="$D gha_out/ksoc01_$a"; fi; done
echo "папки ветвей:$D" | tee "$OUT/dirs.txt"
python3 kid/social01_test.py $D --json "$OUT/social01_test.json" | tee "$OUT/verdict.txt"
python3 kid/social_read.py $D --json "$OUT/social_sum.json" | tee "$OUT/summary.txt"
