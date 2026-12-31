#!/bin/bash
# начало: пусто
# ONION-17B, судья: таблицы случаев из проверок GNU coreutils 9.7. Контроли: сама GNU 9.7, готовые утилиты uutils 0.8.0, заглушки. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
K=$(mktemp -d)
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
# готовые утилиты uutils — той же версии, что пакет uucore
mkdir "$K/uu" "$K/ready"
curl -sSfL --retry 5 http://archive.ubuntu.com/ubuntu/pool/main/r/rust-coreutils/rust-coreutils_0.8.0.orig.tar.gz | tar xz --strip-components 1 -C "$K/uu"
mkdir -p "$K/uu/.cargo"
printf '[source.crates-io]\nreplace-with = "ready"\n[source.ready]\ndirectory = "/crates"\n' > "$K/uu/.cargo/config.toml"
chmod -R a+rwX "$K/uu" "$K/ready"
docker run --rm --network none -v "$K/uu:/uu" -v "$K/kit/crates:/crates:ro" -v "$K/ready:/ready" -w /uu -e CARGO_PROFILE_RELEASE_LTO=false -e CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16 \
  -e CARGO_PROFILE_RELEASE_OPT_LEVEL=1 rust:1.101-bookworm bash -c 'cargo build --release --offline --features unix 2>&1 | tail -15 && cp target/release/coreutils /ready/ && /ready/coreutils --version | head -1'
date -u +%T
python3 -B "$E/judge/controls.py" "$K/kit" "$K/ready" "$OUT"
date -u +%T
ls "$K/kit/utils" | tr '\n' ' '; echo; ls "$K/kit/crates" | wc -l
