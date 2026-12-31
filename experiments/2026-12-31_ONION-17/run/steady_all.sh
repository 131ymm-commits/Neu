#!/bin/bash
# Все виды повторов сразу на одной машине: заодно и под нагрузкой. steady_all.sh ПАПКА_ИТОГА
set -eo pipefail
OUT=$1
BOX="bash experiments/2026-12-31_ONION-17/run/box.sh"
docker image inspect onion17 > /dev/null 2>&1 || zstd -dcq ~/neu-cache/onion17.tar.zst | docker load -q
for job in "whole 300" "disk 1000" "corpus 150" "clock 3"; do
  W=$(mktemp -d); cp -r onion/targz "$W/targz"
  $BOX steady.sh "$W/targz" $job > "$OUT/${job% *}.txt" 2>&1 || echo "не закончено" >> "$OUT/${job% *}.txt" &
done
wait
tail -n 3 "$OUT"/{whole,disk,corpus,clock}.txt
