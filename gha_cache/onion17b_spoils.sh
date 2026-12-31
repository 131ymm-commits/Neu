#!/bin/bash
# начало: пусто
# частей: 5
# вместе: 5
# ONION-17B, мутанты судьи (ворота 5): готовые утилиты uutils портятся по одному месту; замечают ли это закрытые случаи GNU. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
date -u +%T
bash "$E/stand/image.sh" "$K/kit" порчи
date -u +%T
mkdir "$K/uu" "$K/spoils"
curl -sSfL --retry 5 http://archive.ubuntu.com/ubuntu/pool/main/r/rust-coreutils/rust-coreutils_0.8.0.orig.tar.gz -o "$K/uu.tar.gz"
echo "a27be77576951acc2b11b9bed6eeb36f02a9d9e43a2fa422b8a228c03abf3f2a  $K/uu.tar.gz" | sha256sum -c --quiet
tar xzf "$K/uu.tar.gz" --strip-components 1 -C "$K/uu"
mkdir -p "$K/uu/.cargo"
printf '[source.crates-io]\nreplace-with = "ready"\n[source.ready]\ndirectory = "/crates"\n' > "$K/uu/.cargo/config.toml"
chmod -R a+rwX "$K/uu" "$K/spoils"
progs=$(python3 -c "import json, sys; print(*json.load(open('$E/choice.json'))['проверка'][$2 - 1::5])")
docker run --rm --network none -v "$K/uu:/uu" -v "$K/kit/crates:/crates:ro" -v "$K/spoils:/spoils" -v "$E/judge:/judge:ro" -w /uu mutants17b python3 -I /judge/spoils_box.py /uu /spoils 16 $progs
date -u +%T
python3 "$E/judge/spoils.py" "$K/kit" "$PWD/gha_out/onion17b_judge/kept.json" "$K/spoils" "$OUT/spoils_$2.json"
date -u +%T
