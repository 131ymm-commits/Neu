#!/bin/bash
# начало: пусто
# частей: 2
# вместе: 2
# ONION-17B, сухой прогон всей цепочки на заглушках: приговоры, переваривание с приёмкой, счёт, мощность. Бесплатно, моделей нет.
# Попытка 2: стенд больше не зовёт tail и head там, где они спрятаны. Попытка 3: видно, чем кончается текст примера; мера промахов — по средним долям; заглушки learnt и theirs.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
cp "$PWD/gha_out/onion17b_judge/kept.json" "$K/kept.json"
date -u +%T
if [ "$2" = 1 ]; then
  bash "$E/stand/image.sh" "$K/kit"
  date -u +%T
  code=0; python3 "$E/stand/dry.py" "$K/kit" "$K/kept.json" "$K/runs" 2>&1 | tee "$OUT/dry.txt" || code=$?
  (cd "$K" && find runs -name run.json -exec cp --parents {} "$OUT/" \;)
  python3 "$E/stand/peek.py" "$K"/runs/spy/*/talk.json.xz | tee "$OUT/spy_1.txt"
  [ "$code" = 0 ]
else
  bash "$E/stand/image.sh" "$K/kit" порчи
  date -u +%T
  python3 "$E/stand/power.py" 2000 > "$OUT/power.txt" &
  lead() { python3 "$E/stand/lead.py" "$@" --kit "$K/kit" --kept "$K/kept.json" --limit 50; }
  lead write "$K/pilot" --on учимся --arms scratch --stub cat
  lead digest "$K/digest" --errors "$K/pilot" --stub digest | tee "$OUT/digest.txt"
  python3 "$E/stand/peek.py" "$K/digest/переваривание.json.xz" | tee "$OUT/digest_talk.txt"
  find "$K/digest/kit" "$K/digest/notes" -type f | sort | tee "$OUT/shelf.txt"
  cat "$K/digest/kit/README.md" "$K/digest/notes/README.md" "$K/digest/notes/joined.md"
  [ "$(ls "$K/digest/kit/src")" = joined.rs ] && [ "$(ls "$K/digest/notes" | tr '\n' ' ')" = "README.md joined.md " ] && echo "сошлось: принят один честный кусок"
  # счёт на заглушках: базу и записку видно, цепочка room → look → test считается до конца
  lead write "$K/one" --on проверка --arms scratch,crates --stub cat
  lead write "$K/two" --on проверка --arms kit --pieces "$K/digest/kit" --stub cat
  lead write "$K/three" --on wc,sort --arms kit,notes --pieces "$K/digest/kit" --notes "$K/digest/notes" --stub spy
  python3 "$E/stand/peek.py" "$K"/three/*/talk.json.xz | tee "$OUT/spy_2.txt"
  python3 "$E/stand/tally.py" room "$K/one" --out "$OUT/room.json" | head -20
  python3 "$E/stand/tally.py" look "$K/one" "$K/two" --base scratch --out "$OUT/look.json"
  python3 "$E/stand/tally.py" test "$K/one" "$K/two" --base scratch --digest 3 --out "$OUT/test.json" | head -40
  wait
  cat "$OUT/power.txt"
fi
date -u +%T
