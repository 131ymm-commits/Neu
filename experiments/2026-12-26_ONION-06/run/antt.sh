#!/bin/bash
# Сборка проверщика доказательств AnTT (и второго, медленного проверщика antt-core). Выполняется внутри контейнера.
# /rattle — исходники языка, /work — папка, которая сохраняется между прогонами.
set -euo pipefail
[ ! -x /work/bin/antt ] || { echo "AnTT уже собран: $(cat /work/bin/ЧТО)"; exit 0; }
T=$(date +%s)
cd /rattle/antt
rustup toolchain install nightly-2026-08-15 --profile minimal --target x86_64-unknown-linux-musl   # как в rust-toolchain.toml
rustc --version
cd /rattle/rattle
source bootstrap/steps.sh
mkdir -p build/stage{1..5}
build_antt --package antt-core
mkdir -p /work/bin
cp build/cargo/release/antt "build/cargo/$musl/release/antt-core" /work/bin/
echo "AnTT из $(cat /rattle/COMMIT), сборка $(($(date +%s) - T)) с" | tee /work/bin/ЧТО
touch /work/.save
