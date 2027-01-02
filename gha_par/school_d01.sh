#!/bin/bash
# Школа Ноя, учебный день 1 (слова автора 16.12.2026: «а давай будем уже учить Ноя. Мне кажется мы поняли как нужно это делать.
# Подготовительный период окончен. Это не значит что мы останавливаемся в учебе. Все результаты и выводы записываются и анализируются.
# Каждый день ищим апгрейды»). План, ворота телефона и ожидания дня — docs/school/README.md (до запуска).
# Ученик — мозг телефона kid6 (день 5640, H 180, 29 уроков); папка kid6 не трогается, день идёт с копии.
# Предмет 1 «место и счёт» — 6 задач, коды 29–34 мира LADDER (kid/subjects.py); на входе в предмет +30 свежих нейронов (NOAH_GROWS=29:30).
# Жизнь — kid/noah.py (копия жизни kid2; при NOAH_SUBJ=0 бит в бит kid2 — kid/test_noah.py, она идёт первой). Бюджет 170 минут — запас вдвое до предела шага 340.
set -euo pipefail
OUT="$1"; ST="$OUT/state"; PREV=gha_out/kid6_grow/state
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
env -u NOAH_SUBJ -u NOAH_GROWS OMP_NUM_THREADS=1 python3 kid/test_noah.py > "$OUT/test_noah.txt" 2>&1 || { echo "самопроверка школы не прошла"; tail -25 "$OUT/test_noah.txt"; exit 1; }
tail -1 "$OUT/test_noah.txt"
export NOAH_SUBJ=1 NOAH_GROWS=29:30
mkdir -p "$ST"; cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"
(cd kid && python3 noah.py 4000 "../$OUT" "../$ST" $((170*60)))
python3 kid/school_read.py "$PREV" "$ST" "$OUT/log.jsonl" --json "$OUT/summary.json" | tee "$OUT/summary.txt"
rm -f "$ST/log.jsonl"; gzip -9 "$OUT/log.jsonl"
