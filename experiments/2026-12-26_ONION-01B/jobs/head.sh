# Общая шапка заданий ONION-01B. Подключается через source; ждёт OUT. Ставит B (эта папка) и E (стенд пилота, только чтение), печатает машину и хеши входов.
unset ANTHROPIC_API_KEY || true
B="$PWD/experiments/2026-12-26_ONION-01B"; E="$PWD/experiments/2026-12-25_ONION-01"; export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
{ echo "коммит $GITHUB_SHA"; echo "прогон $GITHUB_RUN_ID"; grep -m1 'model name' /proc/cpuinfo; nproc --all; docker --version; python3 --version; git --version; date -u +%FT%TZ; } > "$OUT/machine.txt"
( cd "$PWD/experiments" && find 2026-12-26_ONION-01B 2026-12-25_ONION-01/bench 2026-12-25_ONION-01/cases -type f ! -name '*.pyc' -print0 | sort -z | xargs -0 sha256sum ) > "$OUT/inputs.sha256"
cat "$OUT/machine.txt"
