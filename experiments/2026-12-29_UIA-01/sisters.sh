#!/bin/bash
# sisters.sh ПАПКА_ВЫВОДА ЧАСТЬ — сверх плана, в ответ опыта не идёт (DEVIATIONS.md): почему среда вышла больше моей прикидки — стала ли она хуже после правок или дело в самих программах.
# Пять сестёр — те, на которых шла разведка раскладки (группа О); восемнадцать — основной набор (группа Р). Прежний код — тот, каким шла вторая разведка. Чужое здесь не запускается, только сжимается.
set -euo pipefail
out=$PWD/$1; part=$2; OLD=f472ec6c; w=${UIA_AT:-/mnt/uia}; sudo mkdir -p $w/old $w/five $w/eighteen; sudo chown -R "$(id -u):$(id -g)" $w; c=~/neu-cache-all
CARGO_TARGET_DIR=$w/target cargo build --release --quiet --manifest-path uia/store/Cargo.toml
git archive $OLD uia/store | tar x -C $w/old; CARGO_TARGET_DIR=$w/target_old cargo build --release --quiet --manifest-path $w/old/uia/store/Cargo.toml
for n in photocraft wordcraft gridcraft cadcraft filmcraft; do cp $c/o10-chimera3/x/обычная/$n-cli $w/five/; done
for d in $c/o10-*/p; do n=$(basename "$(dirname "$d")"); n=${n#o10-}; [ -f "$d/$n-cli" ] && cp "$d/$n-cli" $w/eighteen/; done
rm -rf $c; for d in five eighteen; do echo "$d: файлов $(ls $w/$d | wc -l), байт $(cat $w/$d/* | wc -c)" | tee -a "$out/part$part.txt"; done
[ "$(ls $w/eighteen | wc -l)" = 18 ]; [ "$(ls $w/five | wc -l)" = 5 ]
put() { # код набор настройки…
  local code=$1 set=$2; shift 2; local u=$w/target/release/uia; [ "$code" = прежний ] && u=$w/target_old/release/uia
  rm -rf $w/st; r=$($u pack $w/st $w/$set "$@"); said=$($u check $w/st $w/$set | tail -1); echo "$code код, $set, образцов до ${UIA_MOST:-2}, каждый от 1/${UIA_EACH:-20}, настройки $*: $r; сверка: $said" | tee -a "$out/part$part.txt"; }
case $part in
  1) put нынешний five 256 30 base; put нынешний five 256 180 base; put прежний five 256 30 base;;
  2) put прежний eighteen 256 30 base; put нынешний eighteen 256 30 base;;
  3) UIA_MOST=4 UIA_EACH=40 put прежний eighteen 256 30 base;;
esac
