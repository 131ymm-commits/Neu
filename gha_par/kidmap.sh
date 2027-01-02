#!/bin/bash
# Карта связей задач в мозге малыша — тест удаления (слова автора 12.12.2026: «Совмести обучение моделей с картой альтернативных
# доказательств. Соседним чатом»). Разведка, без вердикта. Мозг — gha_out/kid2_grow/state (мир 2), k = 8, 16, 32 нейрона.
set -euo pipefail
OUT="$1"
pip install -q numpy
for k in 8 16 32; do python3 kid/kidmap.py gha_out/kid2_grow/state "$OUT/map_k$k.json" $k; done
