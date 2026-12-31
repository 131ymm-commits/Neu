#!/bin/bash
# начало: пусто
# ONION-17B: вся цепочка на заглушках с новым циклом: сводка вместо потери памяти, правило сдачи, лучшее состояние программы. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
date -u +%T
bash "$E/stand/image.sh" "$K/kit" порчи
date -u +%T; df -h / | tail -1
code=0; python3 "$E/stand/dry.py" "$K/kit" "$K/runs" > "$OUT/dry.txt" 2>&1 || code=$?
grep -E 'сошлось|СОШЛОСЬ|СБОЙ|потрачено|свободно' "$OUT/dry.txt" || true
date -u +%T; df -h / | tail -1
python3 "$E/stand/peek.py" "$K"/runs/spy/*/talk.json.xz > "$OUT/spy.txt"
python3 "$E/stand/peek.py" "$K/runs/digest/переваривание.json.xz" "$K/runs/wreck/починка.json.xz" > "$OUT/digest_talk.txt"
for name in digest wreck again; do cp "$K/runs/$name/digest.json" "$OUT/$name.json"; done
cp "$K/runs/digest/kit/README.md" "$OUT/shelf.md"
python3 "$E/stand/tally.py" room "$K/runs/cat" --out "$OUT/room.json" > /dev/null
python3 "$E/stand/tally.py" look "$K/runs/main" --out "$OUT/look.json" > /dev/null
python3 "$E/stand/tally.py" test "$K/runs/main" --digest 2 --without sed --out "$OUT/test.json" > /dev/null
date -u +%T
[ "$code" = 0 ]
