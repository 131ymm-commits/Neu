#!/bin/bash
# Скачать настоящие программы на раннере и посчитать полноту графа Assay внутри коробки, без сети. edges.sh ПАПКА_ИТОГА
set -eo pipefail
OUT=$PWD/$1; W=$(mktemp -d); mkdir -p "$W/programs" "$W/out"
# Список записан в PLAN.md до счёта.
printf '%s\n' tokio-rs/tokio tokio-rs/axum BurntSushi/ripgrep nextest-rs/nextest astral-sh/uv astral-sh/ruff bytecodealliance/wasmtime rust-lang/cargo rust-lang/rust-analyzer denoland/deno |
  xargs -P 5 -I{} bash -c 'git clone -q --depth 1 "https://github.com/{}" "$1/programs/$(basename {})" || echo "не скачалось: {}"' _ "$W"
bash experiments/2026-12-31_ONION-17/run/box.sh edges_in.sh "$W" || echo "счёт не закончен"
cp "$W"/out/* "$OUT/"
