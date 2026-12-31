#!/bin/bash
# В контейнере: записать случаи всех таблиц GNU. tables.sh ИСХОДНИКИ ПРОГРАММЫ ИТОГ.jsonl
# Таблица — программа на Perl; вместо движка GNU она получает наш Coreutils.pm и вместо прогона пишет случаи.
set -eo pipefail
SRC=$1; BIN=$2; OUT=$3
: > "$OUT"
cd "$(mktemp -d)"
for table in "$SRC"/tests/*/*.pl; do
  name=$(basename "$table")
  code=0
  env -i PATH="$BIN:/usr/bin:/bin" HOME=/tmp TMPDIR=/tmp SHELL=/bin/sh CASES="$OUT" VERSION=9.7 LOCALE_FR=none LOCALE_FR_UTF8=none \
    srcdir="$SRC" abs_srcdir="$SRC" top_srcdir="$SRC" abs_top_srcdir="$SRC" abs_top_builddir="$SRC" built_programs="$(ls "$BIN" | tr '\n' ' ')" \
    perl -w -I/judge -I"$SRC/tests" -MCuSkip -MCoreutils -M"CuTmpdir qw($name)" "$table" 9> /dev/null > /dev/null 2> err || code=$?
  if [ "$code" != 0 ] || [ -s err ]; then echo "таблица $name: код $code, строк в потоке ошибок $(wc -l < err)"; fi
done
echo "таблиц $(ls "$SRC"/tests/*/*.pl | wc -l), случаев $(wc -l < "$OUT")"
