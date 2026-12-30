# начало: пусто
# вместе: 6
# УИА-01: большая папка из 86 618 мелких файлов на дереве, которое пойдёт в план, — укладка, глубина, три чтения подряд, сверка всего. Рядом — код № 399: у него уроки сметали со стола то, что читали. Повтор: исправления по последним двум чтениям независимого проверяющего. Бесплатно.
set -euo pipefail
out=$PWD/$1; w=$HOME/uia-big; before=62735eb954015981d466a5e6c60e932cf6ad707d; mkdir -p "$w"
{
echo "сценарии: коммит $(git rev-parse HEAD), среда $(git rev-parse HEAD:uia/store), прежняя $(git rev-parse "$before:uia/store")"; grep -m1 'model name' /proc/cpuinfo; rustc -V
sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq fuse3 > /dev/null
git worktree add -q --detach "$w/code" "$before"
(cd uia/store; CARGO_TARGET_DIR=$w/now cargo build --release 2>&1 | tail -1); (cd "$w/code/uia/store"; CARGO_TARGET_DIR=$w/was cargo build --release 2>&1 | tail -1)
sudo python3 -B uia/big.py "$w/folder" "$w/now/release/uia" "$w/was/release/uia"
} 2>&1 | tee "$out/big.txt"
