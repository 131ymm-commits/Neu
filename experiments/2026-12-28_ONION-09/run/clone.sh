#!/bin/bash
# clone.sh ПАПКА_ВЫВОДА КЛОН: один клон на своём раннере. Контейнер не видит ни секретов раннера, ни папки репозитория (сценарии — только на чтение).
set -euo pipefail
OUT=$(realpath "$1"); W="$RUNNER_TEMP/work"; mkdir -p "$W"
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
sudo fallocate -l 16G /swap16 && sudo chmod 600 /swap16 && sudo mkswap -q /swap16 && sudo swapon /swap16 || true
echo "клон $2, сценарии: коммит $(git rev-parse HEAD)"; df -h "$W" | tail -1
code=0; docker run --rm -e CLONE="$2" -e LIMIT="${LIMIT:-315}" -e MODE="${MODE:-move}" -e ROUND="${ROUND:-}" -e PART="${PART:-1/1}" -e CARGO_BUILD_JOBS="${JOBS:-4}" ${THREADS:+-e NEXTEST_TEST_THREADS=$THREADS} ${MEMORY:+--memory=$MEMORY --memory-swap=28g} -v "$W:/work" -v "$OUT:/out" -v "$PWD/experiments/2026-12-28_ONION-09/run:/proba:ro" ubuntu:24.04 bash /proba/inside.sh || code=$?
sudo chown -R "$(id -u):$(id -g)" "$OUT"; df -h "$W" | tail -1; echo "код $code"
