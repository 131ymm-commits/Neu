#!/usr/bin/env bash
# ONION-01: собрать образы из закреплённых исходников (gha_out/onion01_fetch/src) и напечатать, что в них стоит. Запуск: bash images.sh libs orig [cover]
set -euo pipefail
B="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$B/../../.." && pwd)"; C="$(mktemp -d)"; trap 'rm -rf "$C"' EXIT
cp -r "$B/Dockerfile" "$B/requirements.txt" "$B/inside" "$C/"; rm -rf "$C/inside/__pycache__"; cp -r "$R/gha_out/onion01_fetch/src" "$C/src"
for t in "$@"; do docker build --progress plain --target "$t" -t "onion01:$t" "$C" > "$C.log" 2>&1 || { tail -60 "$C.log"; exit 1; }; echo "образ $t $(docker image inspect -f '{{.Id}}' "onion01:$t")"; done
docker run --rm --network none onion01:libs sh -c 'python3 --version; pip list --format=freeze 2>/dev/null | tr "\n" " "; echo; for p in shyaml cfn-flip remarshal yamale csvtomd jtbl ydiff rst-lint; do command -v $p && echo "ЛИШНЕЕ: $p в образе libs"; done; true'
docker run --rm --network none onion01:orig sh -c 'for p in shyaml cfn-flip remarshal yamale csvtomd jtbl ydiff rst-lint; do command -v $p || echo "НЕТ $p"; done; python3 -c "import shyaml, cfn_flip, cfn_clean, cfn_tools, remarshal, yamale, csvtomd, jtbl, ydiff, restructuredtext_lint; print(\"модули импортируются\")"'
