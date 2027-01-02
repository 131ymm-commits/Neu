#!/bin/bash
# FMM-01, П5 (17.12.2026; слова автора: «хм умножение больших матриц. давай пробовать»): задание fmm_p5_D — пилот механизма выхода из изолированных схем 4×4×4, ветвь D.
# План, ветви, меры и сиды — experiments/2026-12-15_FMM-01/README.md, §6 «П5». Пилот — не тест: цели нет, его сиды в попытку не входят.
# Замок: файлы fmm/ сверяются с коммитом кода 66b19541; fmm/flip.c — ещё и с коммитом замка f5a74aa8 (и sha256 в escape.py, р4 № 8).
# До счёта — самопроверки fmm/test_escape.py, fmm/test_escape_r4.py (копия теста проверяющего, р4) и fmm/test_fmm_c.py --b; затем сухой прогон цепочки (сиды +90 000).
# Сырой вывод вызовов flip.c — архивами raw_p5_D.tgz и dry/raw.tgz. Ключ API заданию не нужен и снимается.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; CODE=66b195411b4f1f7206f541571b07c7bc163e8169; FLIPC=f5a74aa86ad3c503def4f1335c84329efb2a5768; B=D
pip install -q numpy==2.5.3
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "gcc $(gcc -dumpfullversion)"; echo "$(python3 --version)"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in $(git ls-tree -r --name-only "$CODE" -- fmm/); do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
if [ -n "$(git diff --name-only "$CODE" -- fmm/)" ]; then echo "в fmm/ есть файлы, которых нет в $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
if git diff --quiet "$FLIPC" -- fmm/flip.c; then echo "fmm/flip.c — как в $FLIPC" | tee -a "$OUT/lock.txt"; else echo "fmm/flip.c изменён после $FLIPC — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
J="experiments/2026-12-15_FMM-01/jobs/$(basename "$0")"
cmp -s "$0" "$J" && git diff --quiet HEAD -- "$J" || { echo "задание $0 отличается от $J — остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
echo "задание: $(sha256sum "$0" | cut -c1-64), последний коммит $J: $(git log -1 --format=%H -- "$J")" | tee -a "$OUT/lock.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 fmm/test_escape.py > "$OUT/test_escape.txt" 2>&1
python3 fmm/test_escape_r4.py > "$OUT/test_escape_r4.txt" 2>&1
python3 fmm/test_fmm_c.py --b > "$OUT/test_fmm_c.txt" 2>&1
python3 fmm/escape.py "$B" "$OUT/dry" --workers 4 --dry
tar czf "$OUT/dry/raw.tgz" -C "$OUT/dry" "p5_$B" && rm -rf "$OUT/dry/p5_$B"
python3 fmm/escape.py "$B" "$OUT" --workers 4
tar czf "$OUT/raw_p5_$B.tgz" -C "$OUT" "p5_$B" && rm -rf "$OUT/p5_$B"
