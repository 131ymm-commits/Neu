#!/bin/bash
# SOCIAL-01 — повтор первой волны как тест (14.12.2026; слова автора: «Может какие то механизмы социального взаимодействия моделей маленького Ноя между собой позволят создавать новые слои ЛЛМ? Тоесть посмотрим может появится новый социальный уровень?»): ветвь shuffle10, сиды 100–111.
# Предрегистрация H1, H1b, H2, H3, H4 — docs/2026-12-14_kid_social.md, раздел «SOCIAL-01», коммит регистрации 530e038ca6aefb09239243b83f945589626b6c38 (до прогона). Код сверяется с ним.
set -euo pipefail
OUT="$(realpath "$1")"; REG=530e038ca6aefb09239243b83f945589626b6c38
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/social.py kid/kid2.py kid/gru.py kid/tstat.py kid/social_read.py kid/social01_test.py kid/social01_mutants.py kid/test_social.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_social.py | tee "$OUT/test_social.txt"
if grep -q "^пропуск 8" "$OUT/test_social.txt"; then echo "проверка 8 пропущена (нет git-истории) — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
python3 kid/social01_test.py --selftest | tee "$OUT/selftest.txt"
python3 kid/social01_mutants.py | tee "$OUT/mutants.txt"
export LAB_PAR=4 SOC_EVERY=10000
python3 kid/social.py shuffle10 100 111 "$OUT" 300000
