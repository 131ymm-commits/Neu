# начало: пусто
# вместе: 4
# УИА-01: собственные проверки среды на раннере — сохранность, ночь, глубина, запуск через папку, — тридцать девять порч кода и теоремы основы. Повтор после второго чтения: место, которое ещё дочитывают, ничьи копии, замерший и полный диск, случайная жизнь. Бесплатно.
set -euo pipefail
out=$PWD/$1; w=$HOME/uia-tests; mkdir -p "$w/tmp"; echo "сценарии: коммит $(git rev-parse HEAD), среда $(git rev-parse HEAD:uia/store), теоремы $(git rev-parse HEAD:uia/lean)"
sudo apt-get update -qq; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq fuse3 > /dev/null
export CARGO_TARGET_DIR=$w/target; cd uia/store; rustc -V
all=$(cargo test --release --no-run --message-format=json 2> "$w/build.txt" | python3 -c 'import json, sys; [print(x["executable"]) for x in map(json.loads, sys.stdin) if x.get("executable") and x["profile"]["test"]]')
# три раза подряд, наедине с машиной и по четыре проверки разом: решение среды зависит от измеренного времени, а проверка — не должна
for n in 1 2 4; do for b in $all; do
  echo "== $(basename "$b"), разом $n"; sudo env TMPDIR="$w/tmp" timeout 600 "$b" --test-threads $n 2>&1 | grep -E "^test |panicked|test result"
done; done | tee "$out/tests.txt"
if grep -q "FAILED" "$out/tests.txt"; then echo "ЕСТЬ ПРОВАЛЫ"; exit 1; fi
# порчи кода: каждую из них проверки обязаны поймать
cd ../..; python3 -B uia/harm.py 2 2>&1 | tee "$out/harm.txt"
curl -sSfL -o "$w/lean.tar.zst" https://github.com/leanprover/lean4/releases/download/v4.37.0/lean-4.37.0-linux.tar.zst; tar -C "$w" --zstd -xf "$w/lean.tar.zst"
PATH=$w/lean-4.37.0-linux/bin:$PATH bash uia/check.sh lean 2>&1 | tee "$out/lean.txt"
