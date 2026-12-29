#!/bin/bash
# Внутри контейнера: те же библиотеки системы, что у ONION-10, без Rust.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive; apt-get update -qq; eval "$(sed -n '/^P="/,/"$/p' /e/2026-12-28_ONION-10/run/inside.sh)"
apt-get install -y -qq --no-install-recommends $P > /tmp/apt.txt 2>&1 || for p in $P; do apt-get install -y -qq --no-install-recommends $p >> /tmp/apt.txt 2>&1 || echo "нет пакета $p"; done
echo "библиотеки контейнера готовы"
