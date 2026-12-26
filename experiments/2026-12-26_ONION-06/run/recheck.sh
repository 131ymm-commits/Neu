#!/bin/bash
# Перепроверка с чистого листа: пустой кеш и второй проверщик antt-core (его ядро проверено отдельно). Внутри контейнера.
set -uo pipefail
export PATH=/work/bin:$PATH ANTT_CACHE_DIR=/tmp/fresh
rm -rf /tmp/fresh; mkdir -p /tmp/fresh
P=/tmp/equal_clean; rm -rf $P; cp -r /proba/equal $P; rm -rf $P/broken; sed -i "s|@ANTT@|/rattle/antt|g" $P/antt-project.json; cd $P
t=$(date +%s); antt check src > /out/recheck_antt.txt 2>&1; echo "antt check с пустым кешем: код $?, $(($(date +%s) - t)) с" | tee /out/recheck.txt
t=$(date +%s)
timeout 2400 antt-core --allow-native-ext nat -j 4 \
  --show Equal.Ids.vectorcraft-anicraft --show Equal.Ids.vectorcraft-base \
  --show Equal.Numbers.lightcraft-base --show Equal.Numbers.craft_anything-base --show Equal.Numbers.pdfcraft-base \
  --show Equal.Roman.same-below --show Equal.Roman.differ /tmp/fresh > /tmp/core.txt 2>&1
echo "antt-core: код $?, $(($(date +%s) - t)) с, последняя строка: $(tail -1 /tmp/core.txt | head -c 300)" | tee -a /out/recheck.txt
head -c 30000 /tmp/core.txt > /out/recheck_core.txt
