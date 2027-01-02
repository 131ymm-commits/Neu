#!/bin/bash
# FMM-01, попытка (17.12.2026; слова автора: «хм умножение больших матриц. давай пробовать»): задание fmm_att_C_1 — ветвь C, часть 1 из 4.
# План — README, §6 «Попытка: план»; регистрация — PREREG-FMM-01.md. Сиды части — attempt.seeds_of("C", 1, 4): 120 прогонов на ветвь, сплошными кусками.
# Замок: fmm/ — как в 66b19541 (код ветвей П5), fmm/flip.c — как в f5a74aa8, файлы попытки — как в 29ba5c08; задание — как его копия в jobs/.
# До счёта — самопроверки test_escape.py, test_escape_r4.py, test_fmm_c.py --b, test_attempt_verdict.py; сухой прогон части (сиды +90 000).
# Сырой вывод flip.c хранится только у прогонов с лучшим ≤ 47 (схемы для сверки) и у сухого прогона; у остальных — сводки вызовов в json.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; CODE=66b195411b4f1f7206f541571b07c7bc163e8169; FLIPC=f5a74aa86ad3c503def4f1335c84329efb2a5768; ATT=29ba5c086ee83fcf00cc950b60dfa6b6c31c8204; B=C; J=1; K=4
E=experiments/2026-12-15_FMM-01
pip install -q numpy==2.5.3
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "gcc $(gcc -dumpfullversion)"; echo "$(python3 --version)"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
for c in "$CODE" "$FLIPC" "$ATT"; do git cat-file -e "$c^{commit}" || { echo "нет коммита $c — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; done
for f in $(git ls-tree -r --name-only "$CODE" -- fmm/); do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
if [ -n "$(git diff --name-only "$CODE" -- fmm/)" ]; then echo "в fmm/ есть файлы, которых нет в $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
if git diff --quiet "$FLIPC" -- fmm/flip.c; then echo "fmm/flip.c — как в $FLIPC" | tee -a "$OUT/lock.txt"; else echo "fmm/flip.c изменён после $FLIPC — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
for f in attempt.py attempt_verdict.py test_attempt_verdict.py; do
  if git diff --quiet "$ATT" -- "$E/$f"; then echo "$E/$f — как в $ATT" | tee -a "$OUT/lock.txt"; else echo "$E/$f изменён после $ATT — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
JF="$E/jobs/$(basename "$0")"
cmp -s "$0" "$JF" && git diff --quiet HEAD -- "$JF" || { echo "задание $0 отличается от $JF — остановлено" | tee -a "$OUT/lock.txt"; exit 1; }
echo "задание: $(sha256sum "$0" | cut -c1-64), последний коммит $JF: $(git log -1 --format=%H -- "$JF")" | tee -a "$OUT/lock.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 fmm/test_escape.py > "$OUT/test_escape.txt" 2>&1
python3 fmm/test_escape_r4.py > "$OUT/test_escape_r4.txt" 2>&1
python3 fmm/test_fmm_c.py --b > "$OUT/test_fmm_c.txt" 2>&1
python3 "$E/test_attempt_verdict.py" > "$OUT/test_attempt_verdict.txt" 2>&1
python3 "$E/attempt.py" "$B" "$J" "$K" "$OUT/dry" --workers 4 --dry
tar czf "$OUT/dry/raw.tgz" -C "$OUT/dry" "att_${B}_$J" && rm -rf "$OUT/dry/att_${B}_$J"
python3 "$E/attempt.py" "$B" "$J" "$K" "$OUT" --workers 4
KEEP=$(python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); print(' '.join(str(r['seed']) for r in d['records'] if r.get('best', 99) <= 47))" "$OUT/att_${B}_$J.json")
( cd "$OUT/att_${B}_$J" && ls | grep -E "_($(echo $KEEP | tr ' ' '|'))_" > ../keep_raw.txt || true )
if [ -s "$OUT/keep_raw.txt" ]; then tar czf "$OUT/raw_att_${B}_$J.tgz" -C "$OUT/att_${B}_$J" -T "$OUT/keep_raw.txt"; fi
echo "сырой вывод сохранён у прогонов: ${KEEP:-нет}" | tee -a "$OUT/lock.txt"
rm -rf "$OUT/att_${B}_$J"
