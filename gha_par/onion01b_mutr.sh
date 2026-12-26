#!/usr/bin/env bash
# ONION-01B, шаг 2: сила наборов ветви «правило» на тех же сорока мутантах каждой программы. Портится исходная программа, правила YAML поверх неё - эталон bench/one. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
bash "$E/bench/images.sh" libs orig
Z="$(mktemp -d)"; docker build --progress plain -t onion01:one "$B/bench/one" > "$Z/one.log" 2>&1 || { tail -40 "$Z/one.log"; exit 1; }
docker tag onion01:one onion01:orig      # счётчик мутантов пилота зовёт образ по имени orig: в этом задании под ним лежит образ второй ветви
T="$(mktemp -d)"; cp -r gha_out/onion01b_sets/rule/sets "$T/sets"; cp gha_out/onion01_sets/report.json "$T/"
python3 -B "$E/bench/mutants.py" "$T" "$OUT" shyaml,cfn-flip,remarshal,yamale --n 40
python3 -B - "$OUT" <<"PY"
import json, sys
new = json.load(open(sys.argv[1] + "/mutants.json")); old = json.load(open("gha_out/onion01b_mut/mutants.json"))
for p in new:
    assert [(x["файл"], x["строка"], x["вид"]) for x in new[p]["мутанты"]] == [(x["файл"], x["строка"], x["вид"]) for x in old[p]["мутанты"]], "мутанты не те же: " + p
    print(p, "закрытые: «точно»", old[p]["итог"]["закрытые"], "«правило»", new[p]["итог"]["закрытые"], "| открытые: «точно»", old[p]["итог"]["открытые"], "«правило»", new[p]["итог"]["открытые"], "| копия не прошла", new[p]["итог"]["копия не прошла"])
PY
