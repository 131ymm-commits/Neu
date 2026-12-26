#!/bin/bash
# кеш: compiler
# частей: 6
# Попытка 1. ONION-06: полный компилятор Rattle — только он доказывает договоры. Готового файла разработчики не дают:
# «four to six hours on 12 cores with 32 GiB of memory». Здесь 4 ядра и 16 ГБ, поэтому части идут подряд и продолжают друг друга.
set -euo pipefail
OUT=$(realpath "$1"); source experiments/2026-12-26_ONION-06/run/machine.sh
if [ -e "$K/build/ok3" ]; then echo "компилятор уже собран"; ls -la "$K/bin"; exit 0; fi
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
for d in /mnt ""; do                                    # подкачка: имена библиотеки std занимают 17 ГБ
  [ "$(df --output=avail -BG "${d:-/}" | tail -1 | tr -dc 0-9)" -gt 45 ] || continue
  sudo fallocate -l 32G "$d/swap32" && sudo chmod 600 "$d/swap32" && sudo mkswap -q "$d/swap32" && sudo swapon "$d/swap32" && break
done || true
free -g | cat; df -h | grep -E ' /(mnt)?$' || true
mkdir -p "$K/build"; touch "$K/.save"
EXTRA=(-v "$K/build:/rattle/rattle/build" --name rattle_build)
( while sleep 600; do echo "  … $(date -u +%H:%M) занято $(free -m | awk 'NR==2 {print $3} NR==3 {print "+ подкачка " $3}' | xargs) МБ, готово шагов $(find "$K/build" -maxdepth 3 \( -name 'Mir*' -o -name '*.ok' \) 2> /dev/null | wc -l)"; done ) & W=$!
code=0
( sleep 18600; docker stop -t 5 rattle_build > /dev/null 2>&1 ) & S=$!
JOBS=4 JOB_MEMORY=4 inside /proba/run/compiler.sh || code=$?
kill $W $S 2> /dev/null || true
echo "часть закончена, код $code"; ls "$K/build" | xargs; du -sh "$K/build" | cat; ls "$K/build/stage1/bootstrap.work" 2> /dev/null | wc -l
