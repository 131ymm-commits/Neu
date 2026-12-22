#!/bin/bash
# CORE-03 (разведка): машина ядра из 6 регистров, клетки 2×2, 10 сидов по 100 тыс. шагов.
# Слова автора 21.12.2026: «Да» (клетки матриц и регистры)
set -euo pipefail
OUT=gha_out/core03; mkdir -p "$OUT"; D=experiments/2026-12-21_CORE-03
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain stable >/dev/null
export PATH="$HOME/.elan/bin:$PATH"; lean --version | tee -a "$OUT/machine.txt"
lean "$D/lean/Core3.lean" 2>&1 | tee "$OUT/lean_check.txt"; echo "lean: проверка доказательств прошла" | tee -a "$OUT/lean_check.txt"
printf '#!/bin/bash\nexec lean --run %s\n' "$PWD/$D/lean/Core3.lean" > /tmp/leancore; chmod +x /tmp/leancore
python3 $D/core3_pilot.py --check /tmp/leancore | tee "$OUT/check.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/check.txt"
python3 $D/core3_pilot.py "$OUT/pilot.json" 100000 | tee "$OUT/log.txt"
