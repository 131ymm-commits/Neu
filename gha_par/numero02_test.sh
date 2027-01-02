#!/bin/bash
# NUMERO-02: тест по PREREG ред. 2 (регистрация 83ac403a).
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-02
git merge-base --is-ancestor 83ac403a HEAD && echo "регистрация 83ac403a — предок HEAD" | tee "$OUT/steps.txt"
python3 -m pip install -q numpy==2.5.3
{ echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero2.py $E/PREREG-NUMERO-02.md; git diff --stat 83ac403a HEAD -- $E; } | tee "$OUT/machine.txt"
cd $E
python3 numero2.py test ../../gha_out/numero02_gates/targets_fresh.json ../../gha_out/numero02_calib/calib.json ../../gha_out/numero02_gates/gates.json "$OUT" > "$OUT/test.log" 2>&1; echo "test: код $?" | tee -a "$OUT/steps.txt"
