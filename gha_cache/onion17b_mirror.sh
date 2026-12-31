#!/bin/bash
# начало: пусто
# частей: 3
# вместе: 3
# ONION-17B, новый судья — случаи MirrorCode. Бесплатно, моделей нет.
# Часть 1: живые программы против своих эталонов. Часть 2: вся цепочка на заглушках. Часть 3: верные программы, испорченные по одному месту (ворота 5), и мощность.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
date -u +%T
case $2 in
1)
  bash "$E/stand/image.sh" "$K/kit"
  date -u +%T
  cp "$K/kit/packages.md" "$OUT/packages.md"
  python3 "$E/stand/refs.py" truth "$K/kit" "$OUT/truth.json"
  ;;
2)
  bash "$E/stand/image.sh" "$K/kit" порчи
  date -u +%T
  code=0; python3 "$E/stand/dry.py" "$K/kit" "$K/runs" > "$OUT/dry.txt" 2>&1 || code=$?
  grep -E 'сошлось|СОШЛОСЬ|СБОЙ|потрачено' "$OUT/dry.txt" || true
  date -u +%T
  python3 "$E/stand/peek.py" "$K"/runs/spy/*/talk.json.xz > "$OUT/spy.txt" || true
  python3 "$E/stand/peek.py" "$K/runs/digest/переваривание.json.xz" "$K/runs/wreck/починка.json.xz" > "$OUT/digest_talk.txt" || true
  cp "$K/runs/digest/digest.json" "$OUT/digest.json"; cp "$K/runs/wreck/digest.json" "$OUT/wreck.json"
  python3 "$E/stand/tally.py" room "$K/runs/cat" --out "$OUT/room.json" > /dev/null
  python3 "$E/stand/tally.py" look "$K/runs/main" --out "$OUT/look.json" > /dev/null
  python3 "$E/stand/tally.py" test "$K/runs/main" --digest 2 --out "$OUT/test.json" | head -30
  [ "$code" = 0 ]
  ;;
3)
  python3 "$E/stand/power.py" 2000 > "$OUT/power.txt" &
  bash "$E/stand/image.sh" "$K/kit" порчи
  date -u +%T
  mkdir "$K/src" "$K/spoils"
  take() { curl -sSfL --retry 5 "https://static.crates.io/crates/$1/$1-$2.crate" -o "$K/$1.tar.gz"; echo "$3  $K/$1.tar.gz" | sha256sum -c --quiet; mkdir "$K/src/$1"; tar xzf "$K/$1.tar.gz" --strip-components 1 -C "$K/src/$1"; }
  take hexyl 0.8.0 3713303deef288951ebfc11ffe0bfa18725a7099cbfed5e231c4a470ce53376a
  take choose 1.3.7 d6b78d30d8479d5f57cd1e26192944220a43e641e13ac1274360d9ddd019b81f
  cp -r "$K/kit/mirror/data/correct_code/gron_rust" "$K/src/gron"
  for name in hexyl choose; do
    docker run --rm --user "$(id -u):$(id -g)" -e CARGO_HOME=/tmp/cargo -v "$K/src/$name:/v" -w /v work17m cargo vendor --quiet vendor > /dev/null
    mkdir -p "$K/src/$name/.cargo"; printf '[source.crates-io]\nreplace-with = "ready"\n[source.ready]\ndirectory = "vendor"\n' > "$K/src/$name/.cargo/config.toml"
  done
  chmod -R a+rwX "$K/src" "$K/spoils"
  docker run --rm --network none -v "$K/src:/src" -v "$K/spoils:/spoils" -v "$E/stand/spoils_box.py:/box.py:ro" -w /src mutants17m python3 -I /box.py /src /spoils 40 hexyl choose gron
  date -u +%T
  python3 "$E/stand/refs.py" spoils "$K/kit" "$K/spoils" "$OUT/spoils.json"
  wait
  cat "$OUT/power.txt"
  ;;
esac
date -u +%T
