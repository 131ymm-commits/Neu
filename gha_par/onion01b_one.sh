#!/usr/bin/env bash
# ONION-01B, шаг 2: эталон второй ветви - исходные программы с едиными правилами YAML; сколько ответов меняет каждое правило. Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
bash "$E/bench/images.sh" libs orig
docker build --progress plain -t onion01:one "$B/bench/one" > "$OUT/one.log" 2>&1 || { tail -40 "$OUT/one.log"; exit 1; }; rm "$OUT/one.log"
docker run --rm --network none onion01:one sh -c 'for p in shyaml cfn-flip remarshal yamale; do head -c 200 "$(command -v $p)"; done; ls "$(python3 -c "import site; print(site.getsitepackages()[0])")" | grep _one'
python3 -B "$B/bench/one_count.py" gha_out/onion01_sets/sets "$OUT/one.json.xz"
mkdir -p "$OUT/t"; chmod 777 "$OUT/t"
docker run --rm --init --network none --memory 2g --pids-limit 512 --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --read-only --tmpfs /tmp:exec,size=400m,mode=1777 -v "$B/bench/probe_rules.py:/opt/probe_rules.py:ro" -v "$OUT/t:/out:rw" onion01:one \
  python3 -I -c 'import sys; sys.path.insert(0, "/opt"); import _one, probe_rules as P; [getattr(_one, p)(set(_one.RULES[p.replace("_", "-")])) for p in ("shyaml", "cfn_flip", "remarshal", "yamale")]; P.main("/out/rules.json")'
mv "$OUT/t/rules.json" "$OUT/rules.json"; rmdir "$OUT/t"
