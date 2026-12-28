#!/bin/bash
# box.sh ПАПКА_ВЫВОДА "СЦЕНАРИЙ с сетью" ["СЦЕНАРИЙ без сети"…]: один контейнер на задание. Секретов раннера и папки репозитория он не видит (опыты — только на чтение).
# Первый сценарий собирает, ему нужна сеть; перед вторым сеть отключается: чужие программы запускаются без неё.
set -euo pipefail
OUT=$(realpath "$1"); shift; W="$RUNNER_TEMP/work"; mkdir -p "$W" ~/neu-cache; find ~/neu-cache -mindepth 1 -maxdepth 1 ! -name "${KEEP:-.none}" -exec rm -rf {} +          # чужой кеш не нужен; KEEP — что оставить
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
sudo fallocate -l 32G /swap16 && sudo chmod 600 /swap16 && sudo mkswap -q /swap16 && sudo swapon /swap16 || true
sudo -b python3 -B "$PWD/experiments/2026-12-28_ONION-10/run/guard.py" "$OUT/guard.json" > /dev/null 2>&1 < /dev/null          # сторож памяти: без него photocraft задушил раннер, и журнал пропал
echo "сценарии: коммит $(git rev-parse HEAD)"; df -h "$W" | tail -1; mkdir -p ~/neu-cache-also; R=/e/2026-12-28_ONION-10/run; code=0; first=1
docker run -d --name box --oom-score-adj 500 -e CARGO_BUILD_JOBS="${JOBS:-4}" -e RUSTUP_TOOLCHAIN=1.101.0 -e LIBGL_ALWAYS_SOFTWARE=1 -v "$W:/work" -v "$OUT:/out" -v ~/neu-cache:/cache -v ~/neu-cache-also:/also:ro -v "$PWD/experiments:/e:ro" ubuntu:24.04 sleep infinity > /dev/null
docker exec box bash $R/inside.sh
for what in "$@"; do
  if [ $first = 0 ]; then docker network disconnect bridge box 2> /dev/null || true; fi
  docker exec -w /work box bash -c ". /root/.cargo/env; python3 -B $R/$what" || { code=$?; echo "сценарий «$what»: код $code"; break; }
  first=0
done
sudo pkill -f 'run/guard[.]py' || true; sudo chown -R "$(id -u):$(id -g)" "$OUT" ~/neu-cache; df -h "$W" | tail -1; du -sh ~/neu-cache | cut -f1; echo "код $code"
