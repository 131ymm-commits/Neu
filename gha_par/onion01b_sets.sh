#!/usr/bin/env bash
# ONION-01B, шаг 2: наборы двух ветвей - входы одни, ответы разные; сколько ответов меняет каждое правило на новых входах. Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
python3 -m pip install -q --disable-pip-version-check pyyaml==6.0.3
python3 -B "$B/bench/test_one.py"; python3 -B "$B/bench/test_branches.py" | tail -1
bash "$E/bench/images.sh" libs orig
docker build --progress plain -t onion01:one "$B/bench/one" > "$OUT/one.log" 2>&1 || { tail -40 "$OUT/one.log"; exit 1; }; rm "$OUT/one.log"
python3 -B "$B/bench/branch_sets.py" gha_out/onion01_sets/sets "$OUT"
# эталон: после правки порядка множеств - заново на случаях пилота с запасом, потом на новых наборах; и пробы правил
python3 -B "$B/bench/one_count.py" gha_out/onion01_sets/sets "$OUT/one-pilot.json.xz"
python3 -B "$B/bench/one_count.py" "$OUT/exact/sets" "$OUT/one-new.json.xz"
mkdir -p "$OUT/t"; chmod 777 "$OUT/t"
docker run --rm --init --network none --memory 2g --pids-limit 512 --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --read-only --tmpfs /tmp:exec,size=400m,mode=1777 -v "$B/bench/probe_rules.py:/opt/probe_rules.py:ro" -v "$OUT/t:/out:rw" onion01:one \
  python3 -I -c 'import sys; sys.path.insert(0, "/opt"); import _one, probe_rules as P; [getattr(_one, p)(set(_one.RULES[p.replace("_", "-")])) for p in ("shyaml", "cfn_flip", "remarshal", "yamale")]; P.main("/out/rules.json")'
mv "$OUT/t/rules.json" "$OUT/rules.json"; rmdir "$OUT/t"
