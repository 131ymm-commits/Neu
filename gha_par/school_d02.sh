#!/bin/bash
# Школа Ноя, учебный день 2 (план, ворота телефона и цикл — docs/school/README.md; журнал — docs/school/journal.md).
# Задание сделано из шаблона docs/school/jobs/school_day.sh (scratchpad make_day.py).
# День продолжает жизнь с конца прошлого дня (gha_out/school_d01/state). Предметов открыто 1; рост на входе в предмет — NOAH_GROWS=29:30
# (рост прошлых дней записан в meta.grows и не повторяется). NOAH_FINAL=subject (README §8.4): на последней ступени «новое» —
# задачи нынешнего предмета по их ошибке, а не одна последняя задача (находка 4 SCHOOL р1).
# Сводка: ход дня — против начала дня; ворота второй редакции (README §8.1) — против мозга на телефоне (gha_out/kid6_grow/state);
# правило смены предмета (README §8.2) — со сводкой прошлого дня (gha_out/school_d01_v2/summary.json).
# Самопроверки: kid/test_noah.py и дополнение проверяющего kid/test_noah_r1.py (копия reviewer/rounds/2026-12-16_SCHOOL_1/test_noah_r1.py).
# Бюджет жизни 155 минут: жизнь, две самопроверки и сводка вместе — не больше половины предела шага 340 минут (правило запаса вдвое).
set -euo pipefail
OUT="$1"; ST="$OUT/state"; PREV=gha_out/school_d01/state; REF=gha_out/kid6_grow/state; PREVSUM=gha_out/school_d01_v2/summary.json
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
date -u +"самопроверки с %H:%M:%S UTC"
env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 kid/test_noah.py > "$OUT/test_noah.txt" 2>&1 || { echo "самопроверка школы не прошла"; tail -25 "$OUT/test_noah.txt"; exit 1; }
tail -1 "$OUT/test_noah.txt"
env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 kid/test_noah_r1.py --all > "$OUT/test_noah_r1.txt" 2>&1 || { echo "дополнение самопроверки не прошло"; tail -25 "$OUT/test_noah_r1.txt"; exit 1; }
tail -1 "$OUT/test_noah_r1.txt"
export NOAH_SUBJ=1 NOAH_GROWS=29:30 NOAH_FINAL=subject
mkdir -p "$ST"; cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"
date -u +"жизнь с %H:%M:%S UTC"
(cd kid && python3 noah.py 4000 "../$OUT" "../$ST" $((155*60)))
date -u +"сводка с %H:%M:%S UTC"
python3 kid/school_read.py "$PREV" "$ST" "$OUT/log.jsonl" --ref "$REF" --prev "$PREVSUM" --json "$OUT/summary.json" | tee "$OUT/summary.txt"
date -u +"конец %H:%M:%S UTC"
rm -f "$ST/log.jsonl"; gzip -9 "$OUT/log.jsonl"
