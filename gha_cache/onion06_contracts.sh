#!/bin/bash
# кеш: compiler
# Попытка 3 (попытка 2 упала до проверки договоров: не смогла убрать папку стенда; полный договор у пяти функций и программы texts, чтение строже, сверка с исходниками: DEVIATIONS.md, п. 11).
# ONION-06, пункт 5 плана: чистый прогон. Договоры кусков, библиотеки, программ и настоящего текста клонов
# доказывает сам Rattle обычной сборкой; замена тела куска; нарочно испорченное обязано получить отказ. Читаю только этот прогон.
set -euo pipefail
OUT=$(realpath "$1"); find "$OUT" -mindepth 1 ! -name log.txt -delete     # ответы прошлой попытки не должны сойти за новые
source experiments/2026-12-26_ONION-06/run/machine.sh
E=experiments/2026-12-26_ONION-06
[ "$(sha256sum < "$K/bin/rattle3" | cut -d' ' -f1)" = 3766975e477db29a75ae4b765d91fe4ec3094f4bcc62986fa131cce1e2accda5 ] || { echo "в кеше нет нашего компилятора"; ls -la "$K" "$K/bin" || true; exit 1; }
sudo rm -rf "$K/build" "$K/bazel"                       # ступени компилятора и всё, что собрал стенд; Bazel закрывает свои папки от записи
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
sudo fallocate -l 16G /swap16 && sudo chmod 600 /swap16 && sudo mkswap -q /swap16 && sudo swapon /swap16 || true
if [ ! -x "$K/bin/bazel" ]; then
  U=https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
  curl -fsSL -o "$K/bin/bazel.new" $U; curl -fsSL -o /tmp/bazel.sha256 $U.sha256
  [ "$(sha256sum < "$K/bin/bazel.new" | cut -d' ' -f1)" = "$(cut -d' ' -f1 /tmp/bazel.sha256)" ]
  chmod +x "$K/bin/bazel.new"; mv "$K/bin/bazel.new" "$K/bin/bazel"
fi
mkdir -p "$HOME/rattle/rattle/build"; cp "$K/bin/rattle3" "$HOME/rattle/rattle/build/rattle"
echo "тексты: коммит $(git rev-parse HEAD)"
(cd $E && python3 -B run/test_read_contracts.py && python3 -B clones/check.py | tee "$OUT/verbatim.txt" && { python3 -B clones/source.py | tee "$OUT/source.txt" || echo "сверка с исходниками не сошлась"; } && python3 -B run/price.py > "$OUT/price.json")
date -u +'начало %H:%M:%S UTC'
code=0; LIMIT=1800 inside /proba/run/contracts.sh || code=$?
date -u +'конец %H:%M:%S UTC'; echo "код $code"; free -m | sed -n 1,3p
column -t -s "$(printf '\t')" "$OUT/contracts.tsv"; column -t -s "$(printf '\t')" "$OUT/answers.tsv"
(cd $E && python3 -B run/read_contracts.py "$OUT")
