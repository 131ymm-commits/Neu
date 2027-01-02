#!/bin/bash
# Школа Ноя, учебный день 16 (план, ворота телефона и цикл — docs/school/README.md; журнал — docs/school/journal.md).
# Задание сделано из шаблона docs/school/jobs/school_day.sh (docs/school/jobs/make_day.py).
# День продолжает жизнь с конца прошлого дня (gha_out/school_d15/state). Предметов открыто 4; рост на входе в предмет — NOAH_GROWS=29:30,35:30,41:30,46:30
# (рост прошлых дней записан в meta.grows и не повторяется). NOAH_FINAL=subject (README §8.4): на последней ступени «новое» —
# задачи нынешнего предмета по их ошибке, а не одна последняя задача (находка 4 SCHOOL р1).
# Сводка: ход дня — против начала дня; ворота второй редакции (README §8.1) — против мозга на телефоне (gha_out/school_d04/state);
# правило смены предмета (README §8.2) — со сводкой прошлого дня (gha_out/school_d15/summary.json).
# Самопроверки: kid/test_noah.py и дополнения проверяющего kid/test_noah_r1.py, kid/test_noah_r2.py (копии из reviewer/rounds/2026-12-16_SCHOOL_1 и _2),
# его же kid/test_school_boundary_r2.py и docs/school/jobs/test_make_day.py, моя kid/test_school_r2fix.py (правки по SCHOOL р2);
# с SCHOOL р3 — его kid/test_school_r3.py (E1–E8) и kid/test_school_retry_r3.py (повтор дня), моя kid/test_school_r3fix.py (правки по р3);
# с SCHOOL р4 — его kid/test_school_r4.py (P1–P8: снятие награды при предмете 2, Г4 на свежих, Г4п по задаче, путь страницы) и моя
# kid/test_school_r4fix.py (застой по дням мер начала и конца; вчерашний застой — пересчёт сегодняшним правилом).
# Учебный день — 450 дней жизни (SCHOOL р2 № 7: остановка по часам делала длину дня зависящей от машины раннера: 649 и 493 дня).
# Бюджет жизни 155 минут — только предохранитель; причина остановки — в days.txt. Жизнь, самопроверки (около 10 минут) и сводка вместе — не больше
# половины предела шага 340 минут (правило запаса вдвое).
set -euo pipefail
OUT="$1"; ST="$OUT/state"; PREV=gha_out/school_d15/state; REF=gha_out/school_d04/state; PREVSUM=gha_out/school_d15/summary.json
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
# SCHOOL р2 № 6: смысл параметров — цепочка дней, предмет по правилу смены §8.2, опора — мозг на телефоне, рост, бюджет (номер дня — из имени папки)
python3 docs/school/jobs/make_day.py --chain "$(basename "$OUT" | sed 's/^school_d0*//')" "$PREV" "$PREVSUM" "$REF" 4 29:30,35:30,41:30,46:30 155 | tee "$OUT/chain.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
date -u +"самопроверки с %H:%M:%S UTC"
env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 kid/test_noah.py > "$OUT/test_noah.txt" 2>&1 || { echo "самопроверка школы не прошла"; tail -25 "$OUT/test_noah.txt"; exit 1; }
tail -1 "$OUT/test_noah.txt"
env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 kid/test_noah_r1.py --all > "$OUT/test_noah_r1.txt" 2>&1 || { echo "дополнение самопроверки не прошло"; tail -25 "$OUT/test_noah_r1.txt"; exit 1; }
tail -1 "$OUT/test_noah_r1.txt"
# SCHOOL р2: дополнение проверяющего kid/test_noah_r2.py (копия reviewer/rounds/2026-12-16_SCHOOL_2/test_noah_r2.py; ~50 с) —
# жизнь с NOAH_FINAL на последней ступени, проводка сводки, ворота второй редакции и смена на заглушках настоящей формы
env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 kid/test_noah_r2.py --all > "$OUT/test_noah_r2.txt" 2>&1 || { echo "дополнение самопроверки р2 не прошло"; tail -25 "$OUT/test_noah_r2.txt"; exit 1; }
tail -1 "$OUT/test_noah_r2.txt"
# SCHOOL р2: граница float и генератор задания (его, копии kid/test_school_boundary_r2.py и test_make_day.py) и правки автора по р2 (моя)
for t in "kid/test_school_boundary_r2.py" "docs/school/jobs/test_make_day.py --all" "kid/test_school_r2fix.py --all" \
         "kid/test_school_r3.py --all" "kid/test_school_retry_r3.py" "kid/test_school_r3fix.py --all" \
         "kid/test_school_r4.py --all" "kid/test_school_r4fix.py --all"; do
  f="$OUT/$(basename "${t%% *}" .py).txt"
  env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 $t > "$f" 2>&1 || { echo "самопроверка $t не прошла"; tail -25 "$f"; exit 1; }
  tail -1 "$f"
done
export NOAH_SUBJ=4 NOAH_GROWS=29:30,35:30,41:30,46:30 NOAH_FINAL=subject
# SCHOOL р3 № 5 (патч проверяющего): повтор дня под тем же именем (после коммита частичного вывода) — без следов прошлого прогона:
# noah.py дописывает $ST/log.jsonl, gzip не перезаписывает log.jsonl.gz
rm -rf "$ST" "$OUT/log.jsonl" "$OUT/log.jsonl.gz"; mkdir -p "$ST"; cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"
date -u +"жизнь с %H:%M:%S UTC"
(cd kid && python3 noah.py 450 "../$OUT" "../$ST" $((155*60)))
n=$(wc -l < "$OUT/log.jsonl"); { if [ "$n" -eq 450 ]; then echo "дней жизни $n из 450: полный учебный день"; else echo "дней жизни $n из 450: стоп по часам (предохранитель 155 минут)"; fi; } | tee "$OUT/days.txt"
date -u +"сводка с %H:%M:%S UTC"
# SCHOOL р3 № 6: --days — дни жизни учебного дня; порог застоя — 0,01 на 450 дней жизни (README §8.11). SCHOOL р4 № 2: порог берёт дни
# между мерами начала и конца, журнал сверяется с ними день в день, --days — перекрёстная сверка числа строк
python3 kid/school_read.py "$PREV" "$ST" "$OUT/log.jsonl" --ref "$REF" --prev "$PREVSUM" --days "$n" --json "$OUT/summary.json" | tee "$OUT/summary.txt"
date -u +"конец %H:%M:%S UTC"
rm -f "$ST/log.jsonl"; gzip -9 "$OUT/log.jsonl"
