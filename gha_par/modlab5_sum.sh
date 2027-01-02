#!/bin/bash
# MODLAB-5, сводка теста (KIDLAB-01, 14.12.2026): прогоны частей A и B (gha_out/modlab5_a, gha_out/modlab5_b) — в одну папку, сводка с парами по сиду,
# затем описательная проверка обрыва (урок ERRORS № 398): прогон «ещё растёт», если точность на 300 000 шагов выше, чем на 240 000, на 0,05 и больше.
# Ожидания S1–S10 — docs/2026-12-14_modlab2.md, раздел MODLAB-5 (записаны до теста). Разведка.
set -euo pipefail
OUT="$1"
pip install -q numpy
mkdir -p "$OUT"
cp gha_out/modlab5_a/m7_*_s*.json gha_out/modlab5_b/m7_*_s*.json "$OUT"/
python3 - "$OUT" <<'PY'
import json, glob, os, sys
out = sys.argv[1]; R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "m7_*_s*.json")))]
assert sorted((r["clock"], r["seed"]) for r in R) == sorted((c, s) for c in ("none", "phase", "weight", "noise") for s in range(10, 20)), "не все 40 прогонов"
assert all(r["steps"] == 300000 and r.get("tmax") == 13 and r["order"] == "lsb" for r in R), "не те шаги, длины или порядок"
print(f"прогонов {len(R)}: 4 входа × сиды 10–19, 300 000 шагов, длины 1–13")
PY
python3 kid/modlab.py "$OUT" --summary
python3 - "$OUT" <<'PY'
import json, glob, os, sys
out = sys.argv[1]; R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "m7_*_s*.json")))]
res = {}
for c in ("none", "phase", "weight", "noise"):
    rs = sorted((r for r in R if r["clock"] == c), key=lambda r: r["seed"]); row = {"seeds": [], "acc13": [], "acc20": [], "acc26": []}
    for L in (13, 20):
        cur = [{p["step"]: p[f"acc{L}"] for p in r["curve"]} for r in rs]
        row[f"rising{L}"] = sum(d[300000] - d[240000] >= .05 for d in cur)
    for r in rs:
        row["seeds"].append(r["seed"]); [row[f"acc{L}"].append(round(r["final"][f"acc{L}"], 4)) for L in (13, 20, 26)]
    res[c] = row
    print(f"{c:6s}: ещё растут к концу — 13 цифр у {row['rising13']}, 20 цифр у {row['rising20']} из {len(rs)}; 13 / 20 / 26 цифр по сидам {list(zip(row['acc13'], row['acc20'], row['acc26']))}")
L13 = [r for r in R if r["clock"] in ("phase", "weight") and r["final"]["acc13"] >= .9]
res["pooled_phase_weight"] = {"n_acc13_ge_09": len(L13), "n_acc20_ge_09_of_those": sum(r["final"]["acc20"] >= .9 for r in L13)}
print("phase и weight вместе: 13 цифр ≥ 0,9 у", len(L13), ", из них 20 ≥ 0,9 у", res["pooled_phase_weight"]["n_acc20_ge_09_of_those"])
json.dump(res, open(os.path.join(out, "plateau.json"), "w"), ensure_ascii=False, indent=1)
PY
