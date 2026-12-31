#!/bin/bash
# Дополнение к образу: сторож подписи и настройка, без которой не находились сохранённые чужие пакеты. Затем те же проверки.
set -eo pipefail
OUT=$PWD/$1
CACHE=~/neu-cache
zstd -dcq "$CACHE/onion17.tar.zst" | docker load -q
docker run --name kit onion17 bash -euo pipefail -c '
  export CARGO_INSTALL_ROOT=/opt/kit
  cargo install --locked --quiet cargo-public-api@0.53.0 2> /tmp/log || { tail -20 /tmp/log; exit 1; }
  printf "%s\n" "[source.crates-io]" "replace-with = \"saved\"" "[source.saved]" "directory = \"/opt/vendor\"" > /opt/cargo/config.toml
  rm -rf /usr/local/cargo/registry /tmp/*
  chmod -R a+rX /opt /usr/local/cargo
  cat /opt/cargo/config.toml; ls /opt/kit/bin'
docker commit kit onion17 > /dev/null
docker rm kit > /dev/null
bash experiments/2026-12-31_ONION-17/run/first.sh "$OUT"
docker save onion17 | zstd -q -T0 -6 -o "$CACHE/onion17.tar.zst" -f
ls -la "$CACHE"
touch "$CACHE/.save"
