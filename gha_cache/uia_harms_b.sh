# начало: пусто
# вместе: 5
# УИА-01: порчи кода среды на раннере, часть 2 из трёх, на дереве, которое пойдёт в план. Каждую порчу собственные проверки обязаны поймать; прогон без порчи повторяется перед каждыми девятью. В прошлом прогоне из сорока пяти выжили две: одну проверка перестала замечать после смены счётчика, на другой рядом зависла новая проверка — исправлено; сорок шестая — новая. Бесплатно.
set -euo pipefail
out=$PWD/$1; w=$HOME/uia-harms; mkdir -p "$w/tmp"; echo "сценарии: коммит $(git rev-parse HEAD), среда $(git rev-parse HEAD:uia/store)"
sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq fuse3 > /dev/null; rustc -V
export CARGO_TARGET_DIR=$w/target TMPDIR=$w/tmp; (cd uia/store; cargo build --release --tests 2>&1 | tail -1)
python3 -B uia/harm.py 2 . 2/3 2>&1 | tee "$out/harm.txt"
