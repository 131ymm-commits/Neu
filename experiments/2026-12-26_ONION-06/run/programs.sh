#!/bin/bash
# Программы-«химеры» коротким путём разработчиков (reference/stage0): AnTT сам переводит Rattle в машинный код.
# Этот путь не проверяет ни договоров, ни заимствований — так написано у разработчиков; он только собирает.
# Внутри контейнера. Итог — /out/programs.tsv: программа, код сборки, секунд, байт, sha256, ответ программы.
set -uo pipefail
export ANTT=/work/bin/antt JOBS=${JOBS:-3} JOB_MEMORY=${JOB_MEMORY:-4} ANTT_CACHE_DIR=/work/antt-cache-programs
X=/tmp/proba; rm -rf $X; mkdir -p $X; cp -r /proba/base /proba/libraries /proba/programs $X/; sed -i "s|@RATTLE@|/rattle/rattle|g" $X/programs/*.crates
cd /rattle/rattle
: > /out/programs.tsv
for p in "$@"; do
  t=$(date +%s) code=0
  # папка шагов названа по содержанию: после правки куска старые шаги не подхватятся
  h=$( (cd $X/programs && cat $p.crates && awk 'NR > 1 {print $2}' $p.crates | xargs cat) | sha256sum | cut -c1-12)
  for old in /work/stage0/$p-*; do [ "$old" = "/work/stage0/$p-$h" ] || rm -rf "$old"; done
  W=/work/stage0/$p-$h; mkdir -p $W
  WORK=$W timeout "${LIMIT:-9000}" reference/stage0/stage0.sh --unproved $X/programs/$p.crates /tmp/$p > /tmp/$p.log 2>&1 || code=$?
  { head -c 6000 /tmp/$p.log; echo; echo ...; tail -c 6000 /tmp/$p.log; } > /out/program_$p.txt
  touch /work/.save
  if [ $code = 0 ]; then
    answer=0; timeout 60 /tmp/$p || answer=$?
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' $p $code $(($(date +%s) - t)) $(stat -c %s /tmp/$p) $(sha256sum /tmp/$p | cut -c1-16) $answer | tee -a /out/programs.tsv
  else
    printf '%s\t%s\t%s\t-\t-\t-\n' $p $code $(($(date +%s) - t)) | tee -a /out/programs.tsv
    tail -c 1500 /tmp/$p.log
  fi
done
