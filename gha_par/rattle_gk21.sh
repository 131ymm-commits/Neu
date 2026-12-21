#!/usr/bin/env bash
# Ст. 21 ГК РФ: три независимых перевода в AnTT в понятиях общего словаря (laws/vocab/Vocab.antt),
# затем в сессии — доказательство попарной эквивалентности. Слово автора, 21.12.2026: «Делай».
# Лимит трат: $1.2 на перевод, всего не больше $3.6.
set -euo pipefail
OUT="$(realpath "$1")"
cd "$(dirname "$0")/../rattle"
git clone --depth 1 https://github.com/anthropics/rattle vendor/anthropic-rattle
git -C vendor/anthropic-rattle rev-parse HEAD > "$OUT/anthropic_rattle_sha.txt"
(cd vendor/anthropic-rattle/antt && cargo build --release -q -p antt -p antt-core)
export PATH="$PWD/vendor/anthropic-rattle/antt/target/release:$PATH"
pip install -q -r translator/requirements.txt
for k in a b c; do
  echo "== перевод $k"
  python translator/rattle_translate.py input/gk21.txt -o "$OUT/$k" --vocab laws/vocab/Vocab.antt --max-usd 1.2 --rounds 3 || echo "перевод $k: ненулевой код"
  (cd "$OUT/$k" && antt check --no-cache src) > "$OUT/${k}_check.txt" 2>&1 || true
  rm -f "$OUT/$k/antt-project.json"
done
