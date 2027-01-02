#!/bin/bash
# начало: пусто
# частей: 1
# JUDGE-01 (02.01.2027): правда, исход, ожидания и пересчёт вторым способом. До этого задания в git лежат прогнозы — gha_out/judge01_blind.
set -euo pipefail
out=$1; E=experiments/2027-01-02_JUDGE-01; b=gha_out/judge01_blind
python3 -m pip install -q numpy==2.3.5 2>&1 | tail -1 || true
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
{ date -u; git log -1 --format='прогнозы до правды: %H %cI' -- $b/blind.json; git log -1 --format='план и код: %H %cI' -- $E; sha256sum $E/judge01.py $E/recount.py $E/PLAN.md $b/blind.json $b/home.json; python3 -c 'import sys,numpy;print(sys.version.split()[0],numpy.__version__)'; } | tee "$out/where.txt"
test "$(git log -1 --format=%ct -- $b/blind.json)" -lt "$(date +%s)"
# после прогнозов код не менялся: тот же хеш, что записал judge01_blind
grep -q "$(sha256sum $E/judge01.py | cut -c1-64)" $b/where.txt
python3 $E/judge01.py selftest | tail -1 | tee "$out/selftest.txt"
python3 $E/judge01.py open $b/blind.json $b/home.json "$out/open.json" > "$out/show.txt"
python3 $E/judge01.py expect "$out/open.json" | tee "$out/expect.txt"
python3 $E/recount.py "$out/open.json" $b/blind.json $b/home.json | tee "$out/recount.txt"
# пересчёт умеет говорить «нет»: в испорченном файле он обязан найти расхождение
python3 - "$out/open.json" /tmp/bad.json <<'PY'
import json, sys
d = json.load(open(sys.argv[1])); d['SK']['hit'][5] += 0.002; json.dump(d, open(sys.argv[2], 'w'))
PY
if python3 $E/recount.py /tmp/bad.json $b/blind.json $b/home.json > /dev/null; then echo 'пересчёт не заметил порчи'; exit 1; else echo 'порчу пересчёт заметил' | tee -a "$out/recount.txt"; fi
