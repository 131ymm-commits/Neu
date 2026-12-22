#!/bin/bash
# CORE-05 (разведка): GRU-малыш выбирает инструкцию ядра (Core5.lean) по 8 примерам, без номера урока; ветвь shuf (shuf — ответы примеров перемешаны, контроль).
# Слова автора 21.12.2026: «Да, делай CORE-05»
set -euo pipefail
OUT=gha_out/core05_shuf; mkdir -p "$OUT"; D=experiments/2026-12-21_CORE-05
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain stable >/dev/null
export PATH="$HOME/.elan/bin:$PATH"; lean --version | tee -a "$OUT/machine.txt"
lean "$D/Core5.lean" 2>&1 | tee "$OUT/lean_check.txt"; echo "lean: проверка прошла" | tee -a "$OUT/lean_check.txt"
printf '#!/bin/bash\nexec lean --run %s\n' "$PWD/$D/Core5.lean" > /tmp/leancore; chmod +x /tmp/leancore
python3 $D/core5.py --check /tmp/leancore | tee "$OUT/check.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/check.txt"
python3 $D/core5.py "$OUT/pilot.json" 20000 0,1,2,3,4 shuffle > "$OUT/log.txt"; grep -v "шаг" "$OUT/log.txt"
