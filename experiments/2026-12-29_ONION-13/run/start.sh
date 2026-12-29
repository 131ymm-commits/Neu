#!/bin/bash
# start.sh ЧТО ПАПКА_ВЫВОДА [ЗЕРНО]: готовит раннер (сборщик образов, DwarFS, контейнер с библиотеками, без сети) и отдаёт дело host.py. Секретов нет ни у кого; папку репозитория контейнер видит только на чтение и только опыты.
set -euo pipefail
WHAT=$1; OUT=$(realpath "$2"); SEED=${3:-1}; W=/mnt/o13; V=0.15.10; F=dwarfs-$V-Linux-x86_64.tar.xz; RUN="$PWD/experiments/2026-12-29_ONION-13/run"
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /opt/hostedtoolcache/CodeQL || true
chmod 600 .git/config          # там ключ раннера: пользователь dwarf, от имени которого работает чужой DwarFS, прочесть его не должен
sudo mkdir -p $W/view $W/src $W/out; df -h / | tail -1; echo "сценарии: коммит $(git rev-parse HEAD)"
sudo mount --bind $W/view $W/view; sudo mount --make-rshared $W/view          # образы, смонтированные позже, увидит и контейнер
docker run -d --name box --tmpfs /run13:rw,exec,size=9g -v $W/view:/img:rslave -v $W/src:/src:ro -v $W/out:/out -v "$PWD/experiments:/e:ro" ubuntu:24.04 sleep infinity > /dev/null
( docker exec box bash /e/2026-12-29_ONION-13/run/inside.sh; docker network disconnect bridge box ) & INSIDE=$!
( sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq erofs-utils fuse3 ) > /tmp/apt-host.txt 2>&1 || tail -5 /tmp/apt-host.txt
WANT=$(curl -fsSL https://api.github.com/repos/mhx/dwarfs/releases/tags/v$V | jq -r ".assets[]|select(.name==\"$F\")|.digest" || true); curl -fsSL --retry 3 -o /tmp/$F https://github.com/mhx/dwarfs/releases/download/v$V/$F
HAVE="sha256:$(sha256sum /tmp/$F | cut -d' ' -f1)"; echo "DwarFS $V: $HAVE; на GitHub записано: $WANT"
PIN=$(cat "$RUN/dwarfs.sha256" 2> /dev/null || true); if [ -n "$PIN" ] && [ "$HAVE" != "$PIN" ]; then echo "DwarFS не тот, что в первый раз"; exit 1; fi
sudo mkdir -p /opt/dwarfs; sudo tar xJf /tmp/$F -C /opt/dwarfs --strip-components=1; sudo useradd -r -m dwarf; grep -q '^user_allow_other' /etc/fuse.conf || echo user_allow_other | sudo tee -a /etc/fuse.conf > /dev/null
sudo modprobe erofs; wait $INSIDE; docker exec box bash -c 'curl -sS -m 5 https://github.com > /dev/null 2>&1 && { echo "в контейнере есть сеть, а не должна"; exit 1; } || echo "сети в контейнере нет"'
sudo -u dwarf cat .git/config > /dev/null 2>&1 && { echo "пользователь dwarf читает ключ раннера"; exit 1; }; sudo -u dwarf /opt/dwarfs/bin/mkdwarfs -H 2> /dev/null | sed -n '/Level/,$p' | head -20 || true
sudo CACHES="$HOME/neu-cache-all" GROUPS13="${GROUPS13:-}" KINDS="${KINDS:-}" OWN="${OWN:-}" python3 -B "$RUN/host.py" "$WHAT" "$OUT" "$SEED"; sudo chown -R "$(id -u):$(id -g)" "$OUT"; df -h / | tail -1
