#!/bin/bash
# Запустить сценарий из этой папки внутри образа onion17: без сети, без секретов, от обычного пользователя.
# box.sh СЦЕНАРИЙ ПАПКА [слова…] — папка видна внутри как /w, сценарии — как /run17 (только чтение).
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SCRIPT=$1; DIR=$(cd "$2" && pwd); shift 2
if ! docker image inspect onion17 > /dev/null 2>&1; then zstd -dcq ~/neu-cache/onion17.tar.zst | docker load -q; fi
chmod -R a+rwX "$DIR" 2> /dev/null || true
exec docker run --rm --network none --user 1000 --memory 14g --pids-limit 4000 --tmpfs /scratch:exec,mode=1777,size=6g \
  -e PATH=/opt/kit/bin:/opt/py/bin:/usr/local/cargo/bin:/usr/bin:/bin -e HOME=/scratch/home -e TMPDIR=/scratch/tmp \
  -v "$HERE:/run17:ro" -v "$DIR:/w" -w /w onion17 \
  bash -c 'mkdir -p $HOME $TMPDIR $HOME/.cargo; cp /opt/cargo/config.toml $HOME/.cargo/; export CARGO_HOME=$HOME/.cargo RUSTUP_HOME=/usr/local/rustup; exec bash /run17/"$@"' box "$SCRIPT" "$@"
