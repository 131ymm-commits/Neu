#!/usr/bin/env bash
# Лицензия Windows 11, перенос (план — Rattle laws/windows/ПЛАН.md, коммит 1d1583e, до прогона).
# Слепая LLM: 3 прогона до $0.5; переводчик: 3 перевода до $0.8. Слово автора, 21.12.2026: «давай стандартный пользовательский договор на пользование виндоус».
set -euo pipefail
OUT="$(realpath "$1")"
cd "$(dirname "$0")/../rattle"
pip install -q -r translator/requirements.txt
for k in 1 2 3; do
  python translator/blind_review.py input/windows.txt -o "$OUT/blind_$k.json" --max-usd 0.5 || echo "слепая $k: ненулевой код"
done
git clone --depth 1 https://github.com/anthropics/rattle vendor/anthropic-rattle
git -C vendor/anthropic-rattle rev-parse HEAD > "$OUT/anthropic_rattle_sha.txt"
(cd vendor/anthropic-rattle/antt && cargo build --release -q -p antt -p antt-core)
export PATH="$PWD/vendor/anthropic-rattle/antt/target/release:$PATH"
for k in a b c; do
  echo "== перевод $k"
  python translator/rattle_translate.py input/windows.txt -o "$OUT/$k" --vocab laws/vocab/License.antt --max-usd 0.8 --rounds 3 || echo "перевод $k: ненулевой код"
  (cd "$OUT/$k" && antt check --no-cache src) > "$OUT/${k}_check.txt" 2>&1 || true
  rm -f "$OUT/$k/antt-project.json"
done
