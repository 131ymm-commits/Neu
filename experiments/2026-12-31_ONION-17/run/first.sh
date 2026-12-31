#!/bin/bash
# Первая встреча: проверки программы вместе с живыми образцами, сверка с GNU tar, проба стенда на игрушке, подготовка на программе.
set -eo pipefail
OUT=$1; W=$(mktemp -d)
cp -r onion/targz "$W/targz"
BOX="bash experiments/2026-12-31_ONION-17/run/box.sh"
docker image inspect onion17 > /dev/null 2>&1 || zstd -dcq ~/neu-cache/onion17.tar.zst | docker load -q
$BOX check.sh "$W/targz" > "$OUT/check.txt" 2>&1 || echo "проверки не прошли" >> "$OUT/check.txt" &
$BOX trial.sh "$OUT" > "$OUT/trial.txt" 2>&1 || echo "проба не прошла" >> "$OUT/trial.txt" &
$BOX trial_main.sh "$W/targz" > "$OUT/trial_main.txt" 2>&1 || echo "прогон на игрушке не прошёл" >> "$OUT/trial_main.txt" &
$BOX probe.sh "$W/targz" > "$OUT/probe.txt" 2>&1 || echo "подготовка не прошла" >> "$OUT/probe.txt" &
wait
grep -h "Summary\|РАСХОЖДЕНИЙ\|НЕ ТАК\|не прош\|что повторил бы\|порч:\|GNU tar" "$OUT"/{check,trial,trial_main,probe}.txt | cut -c1-400
