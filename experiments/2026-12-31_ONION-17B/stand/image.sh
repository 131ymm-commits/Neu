#!/bin/bash
# ONION-17B: всё, что нужно стенду. image.sh ПАПКА [порчи]
# В папке появятся: mirror/ — программы, случаи и эталонные ответы MirrorCode; programs.json — указания авторов к программам и как собрать живую; crates/ — обычные пакеты Rust;
#   packages.md — их список; utils/ — исходники утилит uutils. В докере — образы work17m (в нём пишут программу), judge17m (в нём её судят: позвать там некого, кроме sh — его читает один случай sed;
#   папки системных заголовков, как у авторов, есть, но пусты, данные о языках есть) и, если сказано «порчи», mutants17m (в нём портят куски).
# Какие пакеты: список Rust Playground (сто самых скачиваемых, пакеты книги рецептов Rust и всё, что им нужно) и uucore — общая библиотека утилит uutils.
# Чужой код собирается и запускается только в контейнере, без секретов.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(mkdir -p "$1" && cd "$1" && pwd)
W=$(mktemp -d)
BASE=rust:1.101-bookworm
RAW=https://raw.githubusercontent.com
get() { curl -sSfL --retry 5 --retry-all-errors -o "$W/$1" "$2"; echo "$3  $W/$1" | sha256sum -c --quiet; }
get play.toml $RAW/rust-lang/rust-playground/0ff492d866bd0714f1c85ed4f433608d59268278/compiler/base/Cargo.toml 33638ab730614a7562be8cb4ce4a507b3581068531d1550eecbbb0671f555d82
get cook.toml $RAW/rust-lang-nursery/rust-cookbook/1d267472f909fd7038d1d69c972268b3a930a54e/Cargo.toml f07895136683aea6fb62ec6507a901ee3768f847def0663b2a9d89885e30b4e2
get uu.tar.gz http://archive.ubuntu.com/ubuntu/pool/main/r/rust-coreutils/rust-coreutils_0.8.0.orig.tar.gz a27be77576951acc2b11b9bed6eeb36f02a9d9e43a2fa422b8a228c03abf3f2a

git init -q "$OUT/mirror"
git -C "$OUT/mirror" fetch -q --depth 1 https://github.com/epoch-research/MirrorCode "$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["MirrorCode"])' "$HERE/../plan.json")"
git -C "$OUT/mirror" -c advice.detachedHead=false checkout -q FETCH_HEAD
docker run --rm -v "$OUT/mirror:/m:ro" python:3.13-slim bash -c 'pip install -q --disable-pip-version-check --root-user-action=ignore environs pyyaml jsonlines >&2 && cd /m && python -B -c "
import json, sys
from mc import TargetProgram
found = {}
for one in TargetProgram:
    try:
        found[one.value] = {\"about\": one.custom_instructions(), \"run\": one.run_cmd(), \"binary\": one.binary_path(), \"build\": one.build_stage_dockerfile_contents()}
    except ImportError as error:
        print(one.value, error, file=sys.stderr)
print(json.dumps(found))"' > "$OUT/programs.json"

mkdir "$W/x"
tar xzf "$W/uu.tar.gz" -C "$W/x"
mv "$W"/x/uutils-coreutils-*/src/uu "$OUT/utils"
rm -rf "$OUT"/utils/*/{BENCHMARKING.md,benches,LICENSE}
find "$OUT/utils" -xtype l -delete

docker pull -q $BASE
docker image inspect --format '{{index .RepoDigests 0}}' $BASE
mkdir -p "$W/v/src" && echo 'fn main() {}' > "$W/v/src/main.rs"
{ cat "$W/play.toml"; cat <<'TOML'; } > "$W/v/Cargo.toml"

[dependencies.uucore]
version = "=0.8.0"
features = ["backup-control", "buf-copy", "checksum", "colors", "encoding", "entries", "extendedbigdecimal", "fast-inc", "format", "fs", "fsext", "fsxattr", "hardware", "i18n-all", "lines", "mode",
  "parser", "parser-glob", "parser-num", "parser-size", "perms", "pipes", "proc-info", "process", "quoting-style", "ranges", "ringbuffer", "safe-traversal", "signals", "sum", "time", "tty",
  "update-control", "uptime", "utf8", "utmpx", "version-cmp", "wide"]
TOML
docker run --rm --user "$(id -u):$(id -g)" -e CARGO_HOME=/tmp/cargo -v "$W/v:/v" -v "$OUT:/out" -w /v $BASE cargo vendor --quiet /out/crates > /dev/null
python3 -I - "$OUT" "$W/cook.toml" <<'PY'
import sys, tomllib
from pathlib import Path
out, cook = Path(sys.argv[1]), tomllib.loads(Path(sys.argv[2]).read_text())
named = {spec.get("package", name) if isinstance(spec, dict) else name for name, spec in cook["dependencies"].items()} | {"uucore"}
have = {}
for path in sorted((out / "crates").glob("*/Cargo.toml")):
    about = tomllib.loads(path.read_text())["package"]
    have.setdefault(about["name"], []).append((tuple(int(part) for part in about["version"].split("+")[0].split("-")[0].split(".")), about["version"], " ".join(str(about.get("description", "")).split())))
assert named <= set(have), named - set(have)
lines = [f"- {name} {max(have[name])[1]}: {max(have[name])[2][:110]}" for name in sorted(named)]
rest = ", ".join(f"{name} {max(have[name])[1]}" for name in sorted(set(have) - named) if not name.startswith("windows"))
(out / "packages.md").write_text("\n".join(lines) + "\n")
(out / "PACKAGES.txt").write_text("\n".join(lines) + f"\n\nThe others:\n{rest}\n")
print("пакетов", len(have), "| в списке для пишущего", len(named))
PY

docker rm -f kit > /dev/null 2>&1 || true
docker run --name kit --network none $BASE bash -euo pipefail -c '
  rm -rf /usr/share/man /usr/share/info /usr/share/doc /usr/share/locale
  useradd -m -u 1000 writer
'
docker commit kit work17m > /dev/null
docker rm kit > /dev/null
docker rm -f bare > /dev/null 2>&1 || true
docker run --name bare work17m bash -euo pipefail -c '
  apt-get update -qq && apt-get install -y -qq --no-install-recommends locales-all > /dev/null
  rm -rf /var/lib/apt/lists/* /usr/include/* /usr/local/*
  mkdir /usr/local/bin /usr/local/etc /usr/local/games /usr/local/include /usr/local/lib /usr/local/sbin /usr/local/share /usr/local/src
  exec python3 -I -c "
import os, sys
for place in (\"/usr/bin\", \"/usr/sbin\"):
    for one in list(os.scandir(place)):
        if one.name not in (\"true\", \"sh\", \"dash\") and not one.name.startswith(\"python3\"):
            os.unlink(one.path)
"'
docker commit bare judge17m > /dev/null
docker rm bare > /dev/null
if [ "${2:-}" = порчи ]; then
  docker rm -f spoil > /dev/null 2>&1 || true
  docker run --name spoil work17m bash -c 'cargo install --locked --quiet --root /usr/local cargo-mutants@27.1.0 2>&1 | tail -3; rm -rf /usr/local/cargo/registry; cargo mutants --version'
  docker commit spoil mutants17m > /dev/null
  docker rm spoil > /dev/null
fi
rm -rf "$W"
