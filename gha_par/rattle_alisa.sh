#!/usr/bin/env bash
# Перевод начала «Алисы в Стране чудес» в теорию AnTT (язык утверждений Rattle, Anthropic) и проверка antt check.
# Слово автора, 21.12.2026: «Возьми на гитхабе ключ… Он в репозитории Ной». Лимит трат — $3 (--max-usd).
set -euo pipefail
OUT="$(realpath "$1")"
cd "$(dirname "$0")/../rattle"
git clone --depth 1 https://github.com/anthropics/rattle vendor/anthropic-rattle
git -C vendor/anthropic-rattle rev-parse HEAD > "$OUT/anthropic_rattle_sha.txt"
(cd vendor/anthropic-rattle/antt && cargo build --release -q -p antt -p antt-core)
export PATH="$PWD/vendor/anthropic-rattle/antt/target/release:$PATH"
(cd examples/stolitsa && antt check --no-cache src) > "$OUT/stolitsa_check.txt" 2>&1
pip install -q -r translator/requirements.txt
python translator/rattle_translate.py input/alisa_gl1.txt -o "$OUT/alisa" --max-usd 3 --rounds 4 || echo "переводчик вернул ненулевой код"
(cd "$OUT/alisa" && antt check --no-cache src) > "$OUT/alisa_check.txt" 2>&1 || true
rm -f "$OUT/alisa/antt-project.json"
