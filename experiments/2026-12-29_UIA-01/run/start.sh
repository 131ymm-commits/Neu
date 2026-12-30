#!/bin/bash
# start.sh ЧТО ПАПКА_ВЫВОДА ЗЕРНО — готовит раннер и отдаёт дело bench.py. ЧТО: trial, launch, life, sets, rivals, rivals-a … rivals-k или place-НАБОР.
# Стенд запуска — тот же, что в ONION-13: контейнер с библиотеками без сети, чужой код только в нём, DwarFS под пользователем без прав. Секретов у задания нет.
set -euo pipefail
WHAT=$1; OUT=$(realpath "$2"); SEED=${3:-1}; W=/mnt/o13; V=0.15.10; F=dwarfs-$V-Linux-x86_64.tar.xz; OLD="$PWD/experiments/2026-12-29_ONION-13/run"
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
trap 'sudo chown -R "$(id -u):$(id -g)" "$OUT"' EXIT          # и когда дело оборвалось: снятое до этого тоже ответ
sudo mkdir -p $W/view $W/src $W/out /mnt/uia-target; sudo chown "$(id -u)" /mnt/uia-target; echo "сценарии: коммит $(git rev-parse HEAD)"; rustc -V
CARGO_TARGET_DIR=/mnt/uia-target cargo build --release --quiet --manifest-path uia/store/Cargo.toml & BUILD=$!
sudo mount --bind $W/view $W/view; sudo mount --make-rshared $W/view
if [[ $WHAT != place-* && $WHAT != sets && $WHAT != rivals ]]; then
  docker run -d --name box --tmpfs /run13:rw,exec,size=9g -v $W/view:/img:rslave -v $W/src:/src:ro -v $W/out:/out -v "$PWD/experiments:/e:ro" ubuntu:24.04 sleep infinity > /dev/null
  docker exec box bash /e/2026-12-29_ONION-13/run/inside.sh; docker network disconnect bridge box
  docker exec box bash -c 'curl -sS -m 5 https://github.com > /dev/null 2>&1 && { echo "в контейнере есть сеть, а не должна"; exit 1; } || echo "сети в контейнере нет"'
fi
( sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq erofs-utils squashfs-tools fuse3 ) > /tmp/apt-host.txt 2>&1 || tail -5 /tmp/apt-host.txt
curl -fsSL --retry 3 -o /tmp/$F https://github.com/mhx/dwarfs/releases/download/v$V/$F; [ "sha256:$(sha256sum /tmp/$F | cut -d' ' -f1)" = "$(cat "$OLD/dwarfs.sha256")" ] || { echo "DwarFS не тот, что в ONION-13"; exit 1; }
sudo mkdir -p /opt/dwarfs; sudo tar xJf /tmp/$F -C /opt/dwarfs --strip-components=1; sudo useradd -r -m dwarf; grep -q '^user_allow_other' /etc/fuse.conf || echo user_allow_other | sudo tee -a /etc/fuse.conf > /dev/null
chmod 600 .git/config; sudo -u dwarf cat .git/config > /dev/null 2>&1 && { echo "пользователь dwarf читает ключ раннера"; exit 1; }; sudo modprobe erofs; sudo modprobe squashfs; mksquashfs -version | head -1; wait $BUILD
sudo CACHES="$HOME/neu-cache-all" python3 -B experiments/2026-12-29_UIA-01/run/bench.py "$WHAT" "$OUT" "$SEED"; df -h / | tail -1
