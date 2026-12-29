#!/bin/bash
# scout.sh ПАПКА_ВЫВОДА ЧАСТЬ — разведка до плана: какой раскладкой держать холодное. Данные не из будущего замера: пять программ из общего основания (О), набор Silesia, веса маленькой модели. Чужое здесь не запускается, только сжимается; DwarFS — от имени пользователя без прав.
set -euo pipefail
out=$PWD/$1; part=$2; root=$PWD; w=/mnt/uia; sudo mkdir -p $w; sudo chown "$(id -u):$(id -g)" $w
CARGO_TARGET_DIR=$w/target cargo build --release --quiet --manifest-path uia/store/Cargo.toml; U=$w/target/release/uia
src=$w/src; mkdir -p $src
take() { # имя URL...: скачать первое, что отдаётся
  local f=$1; shift; for u in "$@"; do if curl -fsSL --retry 2 -m 600 -o "$f" "$u"; then echo "взято $u: $(stat -c %s "$f") байт, sha256 $(sha256sum "$f" | cut -c1-64)"; return; fi; echo "не отдаётся: $u"; done; return 1; }
case $part in
  1|2|3|4) for n in photocraft wordcraft gridcraft cadcraft filmcraft; do cp ~/neu-cache-all/o10-chimera3/x/обычная/$n-cli $src/; done; name=программы;;
  5) take $w/s.zip https://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip http://sun.aei.polsl.pl/~sdeor/corpus/silesia.zip https://mattmahoney.net/dc/silesia.zip; unzip -q $w/s.zip -d $src; name=Silesia;;
  6) take $src/model.safetensors https://huggingface.co/HuggingFaceTB/SmolLM2-135M/resolve/main/model.safetensors; name=веса;;
esac
rm -rf ~/neu-cache-all; ls -l $src | awk '{print $5, $9}'; df -h $w | tail -1
say() { echo "$name | $*" | tee -a "$out/part$part.txt"; }
say "как есть: $(find $src -type f -printf '%s\n' | awk '{s+=$1} END {print s}')"
ours() { # страниц-в-упаковке суток-до-касания раскладка
  rm -rf $w/st; r=$($U pack $w/st $src "$@"); $U check $w/st $src > /dev/null; say "УИА $*: $r промах $($U miss $w/st 200)"; $U show $w/st >> "$out/show$part.txt"; }
theirs() {
  say "xz -9e одним куском: $(tar cf - -C $src . | xz -9e -T1 | wc -c)" & say "zstd -22, окно 2 ГБ: $(tar cf - -C $src . | zstd --ultra -22 --long=31 -T1 | wc -c)" &
  F=dwarfs-0.15.10-Linux-x86_64.tar.xz; curl -fsSL --retry 3 -o $w/$F https://github.com/mhx/dwarfs/releases/download/v0.15.10/$F; [ "sha256:$(sha256sum $w/$F | cut -d' ' -f1)" = "$(cat experiments/2026-12-29_ONION-13/run/dwarfs.sha256)" ]
  mkdir -p $w/dw $w/im; tar xJf $w/$F -C $w/dw --strip-components=1; chmod 600 .git/config; sudo useradd -r -m dwarf; sudo chown dwarf $w/im; wait
  for o in "" "-S26 -B64" "-l9" "--categorize"; do rm -f $w/im/a; sudo -u dwarf $w/dw/bin/mkdwarfs -i $src -o $w/im/a $o --no-progress --log-level=error > /dev/null; say "DwarFS ${o:-по умолчанию}: $(stat -c %s $w/im/a)"; sudo rm -f $w/im/a; done; }
case $part in
  1) ours 256 30 file; ours 256 30 base;;
  2) ours 256 30 near; ours 1024 30 base;;
  3) ours 4096 30 file; ours 4096 30 near;;
  4) ours 4096 30 base; theirs;;
  5|6) ours 256 30 base; ours 4096 30 base; ours 4096 3650 base; theirs;;
esac
