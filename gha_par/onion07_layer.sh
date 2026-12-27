#!/bin/bash
# ONION-07: на что опирается сама библиотека; только чтение, чужой код не запускается (план — experiments/2026-12-26_ONION-07/PLAN.md, DEVIATIONS.md). Бесплатно. Попытка 1.
set -euo pipefail
W="$RUNNER_TEMP/lib"; mkdir -p "$W"; git -C "$W" init -q; git -C "$W" fetch -q --depth 1 https://github.com/storytold/craft-libs 2490dbdafbea442ce0e31def0090ad2327abc2d2; git -C "$W" checkout -q FETCH_HEAD
python3 -I - "$W" "$1/layer.json" <<'PY'
import json, re, sys, tomllib
from pathlib import Path
root, out = Path(sys.argv[1]), sys.argv[2]; lock = tomllib.loads((root / "Cargo.lock").read_text())["package"]; top = tomllib.loads((root / "Cargo.toml").read_text())
at = lambda p: (re.search(r"storytold/([\w.-]+?)(?:\.git)?[?#]", p.get("source", "")) or [None, "сама" if "source" not in p else "чужие"])[1]
where = {}
for p in lock: where.setdefault(at(p), []).append(p["name"])
others = {k: v for k, v in where.items() if k not in ("сама", "чужие")}
users = {k: sorted({p["name"] for p in lock if at(p) != k and {d.split()[0] for d in p.get("dependencies", [])} & set(v)}) for k, v in others.items()}
lines = {}
for f in sorted(root.rglob("Cargo.toml")):
    for l in f.read_text(errors="replace").splitlines():
        m = re.search(r"storytold/([\w.-]+?)(?:\.git)?\"", l)
        if m and m[1] != "craft-libs" and "git" in l: lines.setdefault(m[1], []).append(f"{f.relative_to(root)}: {l.strip()[:200]}")
json.dump({"пакетов": {k: len(v) for k, v in where.items()}, "пакеты издателя вне библиотеки": others, "кто на них опирается": users, "строки": {k: v[:12] for k, v in lines.items()}, "подмены": {k: str(v)[:120] for k, v in top.get("patch", {}).get("crates-io", {}).items()}}, open(out, "w"), ensure_ascii=False, indent=1)
PY
cat "$1/layer.json" | head -c 1500
