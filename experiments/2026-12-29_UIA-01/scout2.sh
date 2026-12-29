#!/bin/bash
# scout2.sh ПАПКА_ВЫВОДА ЧАСТЬ — вторая разведка раскладки, на тех же пяти программах: сколько образцов брать и когда упаковка сама остаётся образцом.
set -euo pipefail
out=$PWD/$1; part=$2; w=/mnt/uia; sudo mkdir -p $w; sudo chown "$(id -u):$(id -g)" $w
CARGO_TARGET_DIR=$w/target cargo build --release --quiet --manifest-path uia/store/Cargo.toml; U=$w/target/release/uia
src=$w/src; mkdir -p $src; for n in photocraft wordcraft gridcraft cadcraft filmcraft; do cp ~/neu-cache-all/o10-chimera3/x/обычная/$n-cli $src/; done; rm -rf ~/neu-cache-all
ours() { rm -rf $w/st; r=$($U pack $w/st $src "$@"); $U check $w/st $src > /dev/null; echo "образцов до ${UIA_MOST:-2}, порог ${UIA_SHARE:-20} %, каждый от 1/${UIA_EACH:-20} | УИА $*: $r промах $($U miss $w/st 200)" | tee -a "$out/part$part.txt"; $U show $w/st >> "$out/show$part.txt"; }
case $part in
  1) UIA_MOST=4 ours 256 30 base; UIA_MOST=4 UIA_EACH=40 ours 256 30 base;;
  2) UIA_MOST=4 UIA_SHARE=45 ours 256 30 base; UIA_MOST=2 UIA_SHARE=45 ours 256 30 base;;
  3) UIA_MOST=8 UIA_SHARE=45 UIA_EACH=40 ours 256 30 base; UIA_MOST=4 UIA_SHARE=70 ours 256 30 base;;
  4) ours 256 30 both; UIA_MOST=4 UIA_SHARE=45 ours 256 30 both;;
  5) ours 4096 3650 near;;
  6) UIA_MOST=4 UIA_SHARE=45 ours 4096 3650 both;;
esac
