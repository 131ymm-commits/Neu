#!/bin/bash
# Те же архивы, которые люди раздают, после починки: на диске то же, что после GNU tar, время до миллиардной доли секунды? real_again.sh ПАПКА_ИТОГА
# Программа собирается в коробке onion17, а сверяется в Debian 13: там GNU tar 1.35, а в onion17 — 1.34.
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; RUN=$PWD/experiments/2026-12-31_ONION-17/run; W=$(mktemp -d); mkdir "$W/arc"
cp gha_out/onion17_real/list.json "$OUT/list.json"
python3 "$RUN/real_fetch.py" gha_out/onion17_edges/edges.json "$W/arc" "$OUT/list.json" | tee "$OUT/list.txt"
cp -r onion/targz "$W/targz"
bash "$RUN/box.sh" real_again_box.sh "$W"
docker run --rm --network none --user 1000 --cap-drop ALL --security-opt no-new-privileges --read-only --tmpfs /tmp:exec,mode=1777,size=8g \
  -v "$RUN:/run17:ro" -v "$W:/w:ro" python:3.13-slim-trixie sh -c 'tar --version | head -1; python3 -B /run17/odd.py /w/targz.bin /w/arc' | tee "$OUT/real.txt"
