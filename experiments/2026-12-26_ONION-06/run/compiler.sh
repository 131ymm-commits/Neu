#!/bin/bash
# Полный компилятор Rattle из исходников, по ступеням разработчиков (bootstrap.sh), с продолжением после остановки.
# Внутри контейнера; папка build сохраняется между прогонами. Отличия от их сценария: готовые шаги не повторяются,
# одновременно идёт не больше четырёх (у них 12 ядер и 32 ГБ, здесь 4 и 16), и собираем до первой полной ступени, а не до пятой.
set -euo pipefail
T0=$(date +%s); say() { echo "[$(($(date +%s) - T0)) с] $*"; }
rustup toolchain install nightly-2026-08-15 --profile minimal --target x86_64-unknown-linux-musl > /dev/null 2>&1
cd /rattle/rattle
source bootstrap/steps.sh
export ANTT_CACHE_DIR=$PWD/build/stage1/antt-cache
mkdir -p build/stage{1..5}

# Готовый шаг не повторяется: рядом с его файлом лежит отметка.
step() {
  local out="$2/$(name "$3").$4"
  [ ! -e "$out.ok" ] || return 0
  "$1" "$4" --library-crates core,os,access,heap,global,alloc,std --crate-name "$(name "$3")" --output "$out" "${@:5}"
  : > "$out.ok"
}
compile() {
  local crate a n=0 all; all=$(crates "$3")
  for crate in $all; do
    source_step "$1" "$2" "$crate" interface & a=$!
    source_step "$1" "$2" "$crate" codegen-interface
    wait $a
    n=$((n + 1))
  done
  say "  договоры и устройство кусков готовы: $n"
  [ "${4:-object}" = object ] || { for crate in $all; do source_step "$1" "$2" "$crate" "$4"; done; return; }
  for crate in $all; do
    while [ "$(jobs -rp | wc -l)" -ge "${JOBS:-4}" ]; do wait -n; done
    source_step "$1" "$2" "$crate" object &
  done
  while [ "$(jobs -rp | wc -l)" -gt 0 ]; do wait -n; done
}

if [ ! -e build/ok0 ]; then
  if [ -x /work/bin/antt ]; then install -D /work/bin/antt build/cargo/release/antt; else build_antt; fi
  generate_sources
  bootstrap/mounts/generate.sh
  touch build/ok0; say "ступень 0 готова"
fi
if [ ! -e build/ok1 ]; then
  say "ступень 1: AnTT собирает первый компилятор"
  compile_with_antt build/stage1/bootstrap
  touch build/ok1; say "ступень 1 готова"; sha256sum build/stage1/bootstrap
fi
if [ ! -e build/ok2 ]; then
  say "ступень 2: первый компилятор собирает полный"
  compile_with_prover build/stage1/bootstrap build/stage2
  say "  куски готовы, собираем проверщик внутрь"
  build_antt
  build_image
  link build/stage1/bootstrap build/stage2 rattle --image $image
  touch build/ok2; say "ступень 2 готова"; sha256sum build/stage2/rattle
  mkdir -p /work/bin; cp build/stage2/rattle /work/bin/rattle2
fi
if [ ! -e build/ok3 ]; then
  say "ступень 3: полный компилятор собирает себя быстрее"
  optimize build/stage2/rattle build/stage3
  link build/stage2/rattle build/stage3 rattle --image $image
  touch build/ok3; say "ступень 3 готова"; sha256sum build/stage3/rattle
  cp build/stage3/rattle /work/bin/rattle3
fi
