#!/usr/bin/env bash
# ONION-01B: где четыре исходные программы YAML не согласны (план, §6). Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-26_ONION-01B/jobs/head.sh
bash "$E/bench/images.sh" libs orig
mkdir -p "$OUT/t"; chmod 777 "$OUT/t"
docker run --rm --init --network none --memory 2g --pids-limit 512 --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --read-only --tmpfs /tmp:exec,size=400m,mode=1777 -v "$B/bench/probe_rules.py:/opt/probe_rules.py:ro" -v "$OUT/t:/out:rw" onion01:orig python3 -I /opt/probe_rules.py /out/rules.json
mv "$OUT/t/rules.json" "$OUT/rules.json"; rmdir "$OUT/t"
