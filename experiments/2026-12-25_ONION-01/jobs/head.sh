# Общая шапка заданий ONION-01. Подключается через source; ждёт OUT, ставит E (папка опыта), печатает машину и хеши входов.
E="$PWD/experiments/2026-12-25_ONION-01"; export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
{ echo "коммит $GITHUB_SHA"; echo "прогон $GITHUB_RUN_ID"; grep -m1 'model name' /proc/cpuinfo; nproc --all; docker --version; python3 --version; date -u +%FT%TZ; } > "$OUT/machine.txt"
( cd "$E" && mkdir -p tasks cases && find bench cases tasks jobs -type f ! -name '*.pyc' -print0 | sort -z | xargs -0 sha256sum ) > "$OUT/inputs.sha256"
cat "$OUT/machine.txt"
