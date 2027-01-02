#!/bin/bash
# CORE-01 (разведка): ядро малыша на Lean — доказательство core_correct, сверка с Python, пилот «сеть + ядро» (10 сидов).
# Слова автора 21.12.2026: «Да запускай оба. Но тогда попробуй ядро из Лин.»
set -euo pipefail
OUT=gha_out/core01b; mkdir -p "$OUT"; D=experiments/2026-12-21_CORE-01
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y --default-toolchain stable >/dev/null
export PATH="$HOME/.elan/bin:$PATH"; lean --version | tee -a "$OUT/machine.txt"
lean "$D/lean/Core.lean" 2>&1 | tee "$OUT/lean_check.txt"; echo "lean: проверка доказательств прошла" | tee -a "$OUT/lean_check.txt"
printf '#!/bin/bash\nexec lean --run %s\n' "$PWD/$D/lean/Core.lean" > /tmp/leancore; chmod +x /tmp/leancore
python3 $D/core_pilot.py --check /tmp/leancore | tee "$OUT/check.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/check.txt"
python3 $D/core_pilot.py "$OUT/pilot.json" | tee "$OUT/log.txt"
