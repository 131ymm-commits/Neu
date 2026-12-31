#!/bin/bash
# ONION-17B: всё, что нужно стенду, из исходников с проверкой суммы.
#   image.sh ПАПКА [порчи] — в папке появятся: cases.jsonl (таблицы случаев GNU), gnu/ (программы GNU 9.7), coreutils.info,
#   crates/ (обычные пакеты Rust и uucore), utils/ (исходники утилит uutils), busybox; в докере — образы:
#   work17b    — обычный Linux с Rust и утилитами GNU 9.7, в нём пишут программу;
#   judge17b   — он же без утилит GNU, в нём её судят: взять готовый ответ не у кого;
#   mutants17b — work17b и cargo-mutants, в нём портят куски. Только если сказано «порчи».
# Чужой код собирается и запускается только в контейнере, без сети и секретов.
set -eo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
OUT=$(mkdir -p "$1" && cd "$1" && pwd)
W=$(mktemp -d)
get() { curl -sSfL --retry 5 --retry-all-errors -o "$W/$1" "$2"; echo "$3  $W/$1" | sha256sum -c --quiet; }
UBUNTU=http://archive.ubuntu.com/ubuntu/pool/main
CRATES=https://static.crates.io/crates
get gnu.tar.xz $UBUNTU/c/coreutils/coreutils_9.7.orig.tar.xz e8bb26ad0293f9b5a1fc43fb42ba970e312c66ce92c1b0b16713d7500db251bf
get uu.tar.gz $UBUNTU/r/rust-coreutils/rust-coreutils_0.8.0.orig.tar.gz a27be77576951acc2b11b9bed6eeb36f02a9d9e43a2fa422b8a228c03abf3f2a
get vendor.tar.xz $UBUNTU/r/rust-coreutils/rust-coreutils_0.8.0.orig-rust-vendor.tar.xz 7093ac6bd0cbf8f8a037e90012410bb9ca36f1ee041e491a83ca2abefd738f8d
UUCORE=07d779636d827cde4100f0e65ff3fd23b0b1f1195055475c6e6813d425f30c8e
PROCS=da865e8a648b260dbd89fca76d0801995877ab27a4e259b6dec30ba9743b86ab
get uucore.crate $CRATES/uucore/uucore-0.8.0.crate $UUCORE
get uucore_procs.crate $CRATES/uucore_procs/uucore_procs-0.8.0.crate $PROCS

get busybox.deb $UBUNTU/b/busybox/busybox-static_1.36.1-6ubuntu3_amd64.deb 9936a597976a42088f977bfb204b84f02615feb42bb732ff1fdb8bef5b5c13f4
dpkg-deb -x "$W/busybox.deb" "$W/bb" && install -m 755 "$W/bb/usr/bin/busybox" "$OUT/busybox"

# обычные пакеты: набор uutils и сама uucore, как их получил бы любой с crates.io
mkdir -p "$W/x"
tar xJf "$W/vendor.tar.xz" -C "$W/x"
mv "$W/x/rust-vendor" "$OUT/crates"
tar xzf "$W/uu.tar.gz" -C "$W/x"
mv "$W"/x/uutils-coreutils-*/src/uu "$OUT/utils"
rm -rf "$OUT"/utils/*/{BENCHMARKING.md,benches,LICENSE}
find "$OUT/utils" -xtype l -delete
for pack in uucore:$UUCORE uucore_procs:$PROCS; do
  name=${pack%%:*}
  tar xzf "$W/$name.crate" -C "$OUT/crates" && mv "$OUT/crates/$name-0.8.0" "$OUT/crates/$name"
  echo "{\"files\":{},\"package\":\"${pack#*:}\"}" > "$OUT/crates/$name/.cargo-checksum.json"
done

BASE=rust:1.101-bookworm
docker pull -q $BASE
docker image inspect --format '{{index .RepoDigests 0}}' $BASE
docker rm -f kit > /dev/null 2>&1 || true
docker run --name kit --network none -v "$W:/w:ro" -v "$OUT:/out" -v "$HERE/judge:/judge:ro" $BASE bash -euo pipefail -c '
  mkdir /build && cd /build && tar xf /w/gnu.tar.xz && cd coreutils-*
  { FORCE_UNSAFE_CONFIGURE=1 ./configure -q --prefix=/usr && make -s -j"$(nproc)"; } > /tmp/log 2>&1 || { tail -30 /tmp/log; exit 1; }
  mkdir -p /out/gnu && find src -maxdepth 1 -type f -perm -u+x -exec cp {} /out/gnu/ \;
  mv /out/gnu/ginstall /out/gnu/install; cp doc/coreutils.info /out/
  bash /judge/tables.sh "$PWD" /out/gnu /out/cases.jsonl
  for name in $(ls /out/gnu); do if [ -e "/usr/bin/$name" ]; then src/ginstall -m 755 "/out/gnu/$name" "/usr/bin/$name"; fi; done
  /usr/bin/sort --version | head -1
  cd / && rm -rf /build /tmp/log && useradd -m -u 1000 writer
'
docker commit kit work17b > /dev/null
docker rm kit > /dev/null
docker run --name bare --network none -v "$OUT:/out:ro" work17b python3 -I -c '
import os
for name in os.listdir("/out/gnu"):
    for folder in ("/usr/bin", "/usr/sbin"):
        if name not in ("cat", "env") and os.path.lexists(f"{folder}/{name}"):
            os.remove(f"{folder}/{name}")
print("в образе судьи остались", [name for name in os.listdir("/usr/bin") if name in os.listdir("/out/gnu")])
'
docker commit bare judge17b > /dev/null
docker rm bare > /dev/null
if [ "${2:-}" = порчи ]; then
  docker run --name spoil work17b bash -c 'cargo install --locked --quiet --root /usr/local cargo-mutants@27.1.0 2>&1 | tail -3; rm -rf /usr/local/cargo/registry; cargo mutants --version'
  docker commit spoil mutants17b > /dev/null
  docker rm spoil > /dev/null
fi
rm -rf "$W"
