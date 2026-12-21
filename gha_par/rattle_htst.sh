#!/usr/bin/env bash
# Техпроцесс: пастеризация молока HTST (учебная инструкция): три независимых перевода в AnTT в понятиях словаря
# линии пастеризации (laws/vocab/Process.antt); сравнение и проверка на ситуациях — в сессии.
# Слово автора, 21.12.2026: «давай тех процес какой то проанализируй». Лимит: $0.8 на перевод, всего $2.4.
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
  python translator/rattle_translate.py input/htst.txt -o "$OUT/$k" --vocab laws/vocab/Process.antt --max-usd 0.8 --rounds 3 || echo "перевод $k: ненулевой код"
  (cd "$OUT/$k" && antt check --no-cache src) > "$OUT/${k}_check.txt" 2>&1 || true
  rm -f "$OUT/$k/antt-project.json"
done
