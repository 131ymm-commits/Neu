#!/bin/bash
# Порядок страниц в глубине: прежний (похожее рядом, по всему набору) и главами (похожее рядом, но в пределах полстола соседей).
# Настройка до плана УИА-01, на наборах, которых в плане нет. Граница названа до счёта: главы беру, если место на каждом наборе
# вырастет не больше чем на 5 %.
#   order.sh llvm|node|image|ПАПКА КОММИТ_ПРЕЖНЕГО_КОДА          (папка — для пробы сценария)
set -euo pipefail
name=$1 before=$2 w=${ORDER:-$HOME/uia-order}; say() { echo "$(date -u +%H:%M:%S) $*"; }; mkdir -p "$w/src"
say "сценарии: коммит $(git rev-parse HEAD), среда $(git rev-parse HEAD:uia/store), прежняя $(git rev-parse "$before:uia/store")"; rustc -V; nproc; grep -m1 'model name' /proc/cpuinfo
git worktree add -q --detach "$w/code" "$before"
(cd "$w/code/uia/store"; CARGO_TARGET_DIR=$w/t1 cargo build --release 2>&1 | tail -1); (cd uia/store; CARGO_TARGET_DIR=$w/t2 cargo build --release 2>&1 | tail -1); (cd uia/scan; CARGO_TARGET_DIR=$w/t2 cargo build --release 2>&1 | tail -1)
url=; case $name in
  llvm) url=https://github.com/llvm/llvm-project/releases/download/llvmorg-19.1.0/llvm-project-19.1.0.src.tar.xz;;
  node) url=https://nodejs.org/dist/v22.12.0/node-v22.12.0.tar.xz;;
  image) docker pull -q gcc:14; docker inspect --format '{{index .RepoDigests 0}}' gcc:14; docker export "$(docker create gcc:14)" | tar x -C "$w/src" --no-same-owner --exclude='dev/*';;
  *) cp -r "$name" "$w/src/";;
esac
if [ -n "$url" ]; then curl -fsSL --retry 3 -o "$w/x.tar.xz" "$url"; echo "$url $(sha256sum "$w/x.tar.xz" | cut -d' ' -f1)"; tar xJf "$w/x.tar.xz" -C "$w/src" --no-same-owner; rm "$w/x.tar.xz"; fi
find "$w/src" ! -type f ! -type d ! -type l -delete; chmod -R u+rX "$w/src"; say "$name: файлов $(find "$w/src" -type f | wc -l), байт $(find "$w/src" -type f -printf '%s\n' | awk '{s += $1} END {print s}')"
TIMEFORMAT='секунд %R, процессора %U + %S'
place() { echo "$1: место $(du -s --block-size=1 "$w/$1" | cut -f1)"; }
say укладка; time "$w/t2/release/uia" pack "$w/home" "$w/src"; place home; "$w/t2/release/scan" read "$w/home"
for who in "before 1" "chapters 2"; do set -- $who
  say "глубина, $1"; cp -r --sparse=always "$w/home" "$w/$1"; time "$w/t$2/release/uia" tick "$w/$1" 4000; place "$1"
  cp -r --sparse=always "$w/$1" "$w/copy"; "$w/t2/release/scan" read "$w/copy"; "$w/t2/release/scan" move "$w/home" "$w/copy"; rm -r "$w/copy"
done
# сколько это на часах: каждый файл подряд сверяется с исходным. Прежнему порядку — не больше сорока минут
for who in home chapters before; do say "чтение всего подряд, $who"; sync; echo 3 | sudo tee /proc/sys/vm/drop_caches > /dev/null; time timeout 2400 "$w/t2/release/uia" check "$w/$who" "$w/src" || echo "не кончилось за сорок минут или отказ"; done
say готово
