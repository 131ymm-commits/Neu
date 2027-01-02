#!/usr/bin/env bash
# Опыт «слепая LLM против переводчика» (план — Rattle, laws/blind/ПЛАН.md, коммит 19acd80, записан до прогона).
# Слепая LLM: 3 прогона на текст (пастеризация, Мэн), до $0.5 на прогон. Переводчик: 3 перевода Мэна, до $0.8 на перевод.
# Слово автора, 21.12.2026: «а стоит ли именно в лин это все делать или ЛЛМ и тах достаточно хороши? … давай какой нибудь американский известный процесс».
set -euo pipefail
OUT="$(realpath "$1")"
cd "$(dirname "$0")/../rattle"
pip install -q -r translator/requirements.txt
for t in htst maine; do
  for k in 1 2 3; do
    echo "== слепая LLM $t $k"
    python translator/blind_review.py input/$t.txt -o "$OUT/blind_${t}_$k.json" --max-usd 0.5 || echo "слепая $t $k: ненулевой код"
  done
done
git clone --depth 1 https://github.com/anthropics/rattle vendor/anthropic-rattle
git -C vendor/anthropic-rattle rev-parse HEAD > "$OUT/anthropic_rattle_sha.txt"
(cd vendor/anthropic-rattle/antt && cargo build --release -q -p antt -p antt-core)
export PATH="$PWD/vendor/anthropic-rattle/antt/target/release:$PATH"
for k in a b c; do
  echo "== перевод Мэна $k"
  python translator/rattle_translate.py input/maine.txt -o "$OUT/maine_$k" --vocab laws/vocab/Overtime.antt --max-usd 0.8 --rounds 3 || echo "перевод $k: ненулевой код"
  (cd "$OUT/maine_$k" && antt check --no-cache src) > "$OUT/maine_${k}_check.txt" 2>&1 || true
  rm -f "$OUT/maine_$k/antt-project.json"
done
