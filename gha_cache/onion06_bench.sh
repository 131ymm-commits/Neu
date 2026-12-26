#!/bin/bash
# кеш: compiler
# Попытка 1. ONION-06, пункт 5 плана: стенд для доказательств. Машина ждёт моих правок в папке опыта и после каждой
# отвечает, какие цели открыты. Вердикта стенд не даёт: итог считает отдельный чистый прогон.
set -euo pipefail
OUT=$(realpath "$1"); source experiments/2026-12-26_ONION-06/run/machine.sh
E=experiments/2026-12-26_ONION-06 LIVE=$HOME/live
[ -x "$K/bin/rattle3" ] || { echo "в кеше нет компилятора"; ls -la "$K" "$K/bin" || true; exit 1; }
rm -rf "$K/build"                                       # ступени сборки компилятора (6,6 ГБ) больше не нужны
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
sudo fallocate -l 16G /swap16 && sudo chmod 600 /swap16 && sudo mkswap -q /swap16 && sudo swapon /swap16 || true
if [ ! -x "$K/bin/bazel" ]; then
  U=https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
  curl -fsSL -o "$K/bin/bazel.new" $U; curl -fsSL -o /tmp/bazel.sha256 $U.sha256
  [ "$(sha256sum < "$K/bin/bazel.new" | cut -d' ' -f1)" = "$(cut -d' ' -f1 /tmp/bazel.sha256)" ]
  chmod +x "$K/bin/bazel.new"; mv "$K/bin/bazel.new" "$K/bin/bazel"
fi
mkdir -p "$HOME/rattle/rattle/build"; cp "$K/bin/rattle3" "$HOME/rattle/rattle/build/rattle"
git worktree add -q --detach "$LIVE" HEAD

fresh() { git -C "$LIVE" fetch -q origin "$GITHUB_REF_NAME" && git -C "$LIVE" checkout -q -f --detach FETCH_HEAD; }
publish() {                                             # ответы круга — сразу в ветку, чтобы я их прочёл
  local i
  for i in 1 2 3 4 5 6; do
    if fresh; then
      mkdir -p "$LIVE/gha_out/onion06_bench"; cp "$OUT"/round_*.txt "$LIVE/gha_out/onion06_bench/"
      git -C "$LIVE" add -A gha_out/onion06_bench
      if git -C "$LIVE" diff --cached --quiet; then return 0; fi
      git -C "$LIVE" -c user.name=Claude -c user.email=noreply@anthropic.com commit -q -m "Стенд ONION-06: круг $1"
      if git -C "$LIVE" push -q origin "HEAD:$GITHUB_REF_NAME"; then return 0; fi
    fi
    sleep 7
  done
  echo "круг $1 не попал в ветку"
}

fresh
docker run -d --init --name bench --user "$(id -u):$(id -g)" -e HOME=/tmp/home --tmpfs /tmp:exec,mode=1777,size=6g \
  -v "$HOME/rattle:/rattle" -v "$K:/work" -v "$LIVE/$E:/proba:ro" -v "$OUT:/out" $IMAGE sleep infinity > /dev/null
docker exec bench bash -c 'source /proba/run/bazel.sh; bz version; build/rattle --help 2>&1 | head -5; bz info 2>&1 | tail -30' > "$OUT/round_00.txt" 2>&1 || true
date -u +'готов к работе в %H:%M:%S UTC' >> "$OUT/round_00.txt"; publish 00

T0=$(date +%s) seen=$T0 last="" first=1
n=$(ls "$OUT" | sed -n 's/^round_0*\([0-9][0-9]*\)\.txt$/\1/p' | sort -n | tail -1); n=${n:-0}   # номера кругов идут дальше, прошлые ответы не затираются
while :; do
  fresh || true
  now=$(cd "$LIVE/$E" && find BUILD.bazel bodies.bzl base libraries programs clones run/ask.txt run/bench_step.sh run/bazel.sh -type f | sort | xargs sha256sum | sha256sum)
  if [ "$now" != "$last" ]; then
    last=$now n=$((n + 1)) r=$(printf %02d "$n")
    echo "круг $r начат в $(date -u +%H:%M:%S), коммит $(git -C "$LIVE" rev-parse --short HEAD)"
    if grep -q '^стоп' "$LIVE/$E/run/ask.txt"; then echo "велено закончить"; break; fi
    docker exec bench bash /proba/run/bench_step.sh "$r" || echo "круг $r: сбой сценария"
    [ -z "$first" ] || { touch "$K/.save"; first=""; }  # логика языка и договоры core проверены — их стоит сохранить
    publish "$r"; seen=$(date +%s)
  fi
  if [ $(($(date +%s) - seen)) -gt 3000 ]; then echo "50 минут без правок"; break; fi
  if [ $(($(date +%s) - T0)) -gt 9600 ]; then echo "160 минут — предел стенда"; break; fi
  sleep 12
done
docker exec bench bash -c 'source /proba/run/bazel.sh; bz shutdown' || true
docker rm -f bench > /dev/null
du -sh "$K"/* | cat; free -m | sed -n 1,3p
