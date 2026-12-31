#!/bin/bash
# Внутри коробки mutants17m: испортить один кусок базы по одному месту и спросить его судью. spoil.sh КУСОК СКОЛЬКО_ПОРЧ ДОРОЖКА
# Дорожка — своя копия базы со своей сборкой: чужие пакеты собираются в ней один раз, а куски портятся по очереди прямо в ней.
set -eo pipefail
lane="/build/lane-$3"
export CARGO_TARGET_DIR="$lane/target" TMPDIR="$lane/tmp" CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
mkdir -p "$lane/tmp" "/build/spoils/$1"
rm -rf "$lane/kit" && cp -r /work "$lane/kit"  # заново: прошлый кусок мог остаться испорченным
cd "$lane/kit"
for other in src/*.rs; do  # чужих судей не собирать на каждую порчу заново; общий помощник судей остаётся
  [ "$other" = "src/$1.rs" ] || rm -f "tests/${other#src/}"
done
count=$(cargo mutants --list --file "src/$1.rs" | wc -l)
parts=$(((count + $2 - 1) / $2))
echo "$count places to spoil"
[ "$count" -gt 0 ] || exit 0
code=0
# 1100 меньше предела коробки: по нему cargo-mutants сам снимает судью; коробка убила бы только его, а зависший судья остался бы крутить все процессоры
timeout 1100 cargo mutants --cap-lints=true --in-place --file "src/$1.rs" --shard "0/$parts" --sharding round-robin --timeout 100 --no-shuffle --colors never --output "/build/spoils/$1" -- --test "$1" 2>&1 | tail -15 || code=$?
# 0 — судья заметил всё, 2 — что-то пропустил, 3 — кто-то завис; прочее — сбой самой приёмки или судья падает на исправном куске
case $code in 0 | 2 | 3) ;; *) exit "$code" ;; esac
