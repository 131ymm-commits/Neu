#!/bin/bash
# Кросс-база (слова автора 13.12.2026: «делай генерацию ии. не нужно ничего снимать»; «или блендер сделает сцену»):
# проба цепочки «сцена кодом → рендер на раннере → mp4». Сцена — crossbase/blender_demo.py; 96 кадров (4 с), 960×540.
# Проверяется цепочка, не качество. Протокол — docs/2026-12-14_crossbase_protocol.md.
set -euo pipefail
OUT="$1"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq blender ffmpeg fonts-dejavu-core > /dev/null
blender --version | head -1
T0=$(date +%s)
blender -b -noaudio --python-exit-code 1 -P crossbase/blender_demo.py -- "$OUT/render" 96 > "$OUT/blender.log" 2>&1 || { tail -60 "$OUT/blender.log"; exit 1; }
grep -E "кадров|Traceback|Error" "$OUT/blender.log" || true; tail -3 "$OUT/blender.log"
echo "рендер: $(( $(date +%s) - T0 )) с"
ffmpeg -loglevel error -y -framerate 24 -i "$OUT/render/frames/%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 26 -movflags +faststart "$OUT/noy_demo.mp4"
ffmpeg -loglevel error -y -i "$OUT/render/frames/0072.png" -q:v 4 "$OUT/kadr_72.jpg"
rm -rf "$OUT/render"; tail -40 "$OUT/blender.log" > "$OUT/blender_tail.log"; rm "$OUT/blender.log"
ls -la "$OUT"
