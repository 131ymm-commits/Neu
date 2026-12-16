#!/bin/bash
# Девять самопроверок задания дня (цикл docs/school/jobs/school_day.sh, e95ce00a) в песочнице $1 (копия дерева предмета).
# Окружение — как в шаблоне: KID_* экспортированы, NOAH_* сняты, OMP_NUM_THREADS=1. Вывод каждой — в $2/<имя>.txt, время — в $2/times.txt.
# $3 (необязательно) — «fast»: до первого провала (без --all), иначе — как в шаблоне.
set -u
SB="$1"; O="$2"; MODE="${3:-full}"; mkdir -p "$O"; : > "$O/times.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$(cd "$(dirname "$0")" && pwd)/_tmp/tmp"
cd "$SB"
rc_all=0
for t in "kid/test_noah.py" "kid/test_noah_r1.py --all" "kid/test_noah_r2.py --all" "kid/test_school_boundary_r2.py" "docs/school/jobs/test_make_day.py --all" \
         "kid/test_school_r2fix.py --all" "kid/test_school_r3.py --all" "kid/test_school_retry_r3.py" "kid/test_school_r3fix.py --all"; do
  if [ "$MODE" = "fast" ]; then t="${t% --all}"; fi
  f="$O/$(basename "${t%% *}" .py).txt"; s=$(date +%s.%N)
  env -u NOAH_SUBJ -u NOAH_GROWS -u NOAH_FINAL OMP_NUM_THREADS=1 python3 $t > "$f" 2>&1; rc=$?
  e=$(date +%s.%N); printf "%s rc=%d %.1fs\n" "${t%% *}" $rc $(echo "$e - $s" | bc) >> "$O/times.txt"
  if [ $rc -ne 0 ]; then rc_all=1; fi
done
exit $rc_all
