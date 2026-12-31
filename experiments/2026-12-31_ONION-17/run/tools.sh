#!/bin/bash
# ONION-17, шаг 1: все инструменты и чужие пакеты — в один образ, который дальше работает без сети.
# Чужой код собирается и запускается только внутри контейнера: без секретов, папка репозитория в него не попадает, только копия программы.
set -eo pipefail
OUT=$PWD/$1
CACHE=~/neu-cache
BASE=rust:1.101-bookworm
docker pull -q "$BASE" || { BASE=rust:1-bookworm; docker pull -q "$BASE"; }
docker image inspect --format '{{index .RepoDigests 0}}' "$BASE"
W=$(mktemp -d)
cp -r onion/targz "$W/targz"
# вторая копия — с прошлой версией одного чужого пакета: для перемены «сменилась версия»
cp -r onion/targz "$W/older"
chmod -R a+rwX "$W"

docker run --name kit -v "$W:/w" "$BASE" bash -euo pipefail -c '
  rustc -vV; python3 --version
  rustup component add llvm-tools 2> /dev/null
  apt-get update -qq > /dev/null; apt-get install -y -qq python3-venv time > /dev/null
  export CARGO_INSTALL_ROOT=/opt/kit
  install() { cargo install --locked --quiet "$@" 2> /tmp/log || { tail -20 /tmp/log; exit 1; }; echo "поставлен $1"; }
  install cargo-nextest@0.9.155
  install cargo-mutants@27.1.0
  install cargo-affected@0.4.1
  install cargo-impact@0.5.0
  python3 -m venv /opt/py
  git clone -q https://github.com/OmShiv/assay-research /opt/assay
  git -C /opt/assay checkout -q 87a8ae3
  /opt/py/bin/pip install -q hashloom==0.6.0 /opt/assay 2>&1 | grep -v notice || true
  /opt/py/bin/pip freeze | tr "\n" " "; echo
  cd /w/older && cargo update -q -p crc32fast --precise 1.5.5
  cd /w/targz && cargo vendor -q --locked --versioned-dirs --sync /w/older/Cargo.toml /opt/vendor > /tmp/config
  mkdir -p /opt/cargo; cat /tmp/config; cp /tmp/config /opt/cargo/config.toml; cp ../older/Cargo.lock /opt/older.lock
  ls /opt/vendor | tr "\n" " "; echo
  rm -rf /usr/local/cargo/registry /tmp/*
  useradd -m -u 1000 neu
  chmod -R a+rX /opt /usr/local/cargo /usr/local/rustup
'
docker commit kit onion17 > /dev/null
docker rm kit > /dev/null
mkdir -p "$CACHE"
docker save onion17 | zstd -q -T0 -6 -o "$CACHE/onion17.tar.zst" -f
ls -la "$CACHE"
touch "$CACHE/.save"

BOX="bash experiments/2026-12-31_ONION-17/run/box.sh"
echo "== проверки программы, первый раз — вместе с живыми образцами; сети нет"
$BOX check.sh "$W/targz" || echo "проверки не прошли"
echo "== проба стенда на игрушке с известными ответами"
$BOX trial.sh "$OUT" || echo "проба не прошла"
echo "== стенд на самой программе: только подготовка"
$BOX probe.sh "$W/targz" || echo "подготовка не прошла"
