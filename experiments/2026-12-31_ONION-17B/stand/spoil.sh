#!/bin/bash
# Внутри коробки mutants17b: испортить один кусок базы по одному месту и спросить его судью. spoil.sh КУСОК СКОЛЬКО_ПОРЧ
set -eo pipefail
unset CARGO_TARGET_DIR  # у каждой порчи своя копия и своя сборка
cd /work
count=$(cargo mutants --list --file "src/$1.rs" | wc -l)
parts=$(((count + $2 - 1) / $2))
echo "порч $count, берём каждую ${parts}-ю"
[ "$count" -gt 0 ] || exit 0
mkdir -p "/build/$1"
code=0
cargo mutants --file "src/$1.rs" --shard "0/$parts" --sharding round-robin --jobs 4 --timeout 60 --no-shuffle --colors never --output "/build/$1" -- --test "$1" 2>&1 | tail -15 || code=$?
# 0 — судья заметил всё, 2 — что-то пропустил, 3 — кто-то завис; прочее — сбой самой приёмки или судья падает на исправном куске
case $code in 0 | 2 | 3) ;; *) exit "$code" ;; esac
