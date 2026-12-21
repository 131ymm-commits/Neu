#!/bin/bash
# CORE-04 (разведка): малыш со школой по ступеням и библиотекой выученных регистров (ядро Core3.lean); контроль — ложная школа.
# Слова автора 21.12.2026: «да делай мне нравится»
set -euo pipefail
OUT=gha_out/core04; mkdir -p "$OUT"; D=experiments/2026-12-21_CORE-04
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain stable >/dev/null
export PATH="$HOME/.elan/bin:$PATH"; lean --version | tee -a "$OUT/machine.txt"
lean "$D/Core3.lean" 2>&1 | tee "$OUT/lean_check.txt"; echo "lean: проверка прошла" | tee -a "$OUT/lean_check.txt"
printf '#!/bin/bash\nexec lean --run %s\n' "$PWD/$D/Core3.lean" > /tmp/leancore; chmod +x /tmp/leancore
python3 $D/core4_school.py --check /tmp/leancore | tee "$OUT/check.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/check.txt"
python3 $D/core4_school.py "$OUT/pilot.json" 20000 | tee "$OUT/log.txt"
