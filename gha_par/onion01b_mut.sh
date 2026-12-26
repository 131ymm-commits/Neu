#!/usr/bin/env bash
# ONION-01B, шаг 2: сила новых наборов ветви «точно» на тех же сорока мутантах каждой программы, что в пилоте. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
bash "$E/bench/images.sh" libs orig
T="$(mktemp -d)"; cp -r gha_out/onion01b_sets/exact/sets "$T/sets"; cp gha_out/onion01_sets/report.json "$T/"
python3 -B "$E/bench/mutants.py" "$T" "$OUT" shyaml,cfn-flip,remarshal,yamale --n 40
python3 -B - "$OUT" <<"PY"
import json, sys
new = json.load(open(sys.argv[1] + "/mutants.json")); old = {}
for i in range(1, 6): old |= json.load(open(f"gha_out/onion01_mut{i}/mutants.json"))
for p in new: print(p, "закрытые ловили", old[p]["итог"]["закрытые"], "ловят", new[p]["итог"]["закрытые"], "| открытые ловили", old[p]["итог"]["открытые"], "ловят", new[p]["итог"]["открытые"], "| копия не прошла", new[p]["итог"]["копия не прошла"])
PY
