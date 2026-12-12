"""Сводка лаборатории: по ветвям — среднее и разброс по сидам; разность с full с интервалом
(точка ± 1,96·ст.откл. бутстрепа по сидам). Разведка: вердиктов нет, множественные сравнения не поправлены.
python3 kid/lab_summary.py gha_out <out.json>"""
import glob, json, os, sys, numpy as np
from kid2 import FAM
root, outp = sys.argv[1], sys.argv[2]; pre = sys.argv[3] if len(sys.argv) > 3 else "lab_"; R = {}
for d in sorted(glob.glob(os.path.join(root, pre + "*"))):
    S = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "summary_s*.json")))]
    if S: R[os.path.basename(d)[len(pre):]] = S
rng = np.random.default_rng(0); res = {}
def ci(a, b):
    a, b = np.array(a), np.array(b); pt = a.mean() - b.mean()
    bs = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(4000)]
    s = float(np.std(bs)); return [round(pt, 4), round(pt - 1.96 * s, 4), round(pt + 1.96 * s, 4)]
for k, S in R.items():
    m = {x: [s["final"][x] for s in S] for x in ("ign", "self", "ood", "ood10", "self_T") if x in S[0]["final"]}
    res[k] = {"n": len(S), **{x: [round(float(np.mean(v)), 4), round(float(np.std(v)), 4)] for x, v in m.items()},
              "day_all_open": [s["day_all_open"] for s in S],
              "per_family_ign": {FAM[f][0]: round(float(np.mean([1 - s["final"]["per"][f][0] for s in S])), 3) for f in range(min(len(FAM), min(len(s0["final"]["per"]) for s0 in S)))},
              "per_family_ood": {FAM[f][0]: round(float(np.mean([s["final"]["per"][f][2] for s in S])), 3) for f in range(min(len(FAM), min(len(s0["final"]["per"]) for s0 in S)))}}
    if "full" in R and k != "full":
        res[k]["minus_full"] = {x: ci(m[x], [s["final"][x] for s in R["full"]]) for x in m}
json.dump(res, open(outp, "w"), ensure_ascii=False, indent=1)
print(f"{'ветвь':14s} n  незнание      самообман     5-значные     разн. с full: незн / 5-знач")
for k, r in res.items():
    d = r.get("minus_full", {}); print(f"{k:14s} {r['n']:2d} {r['ign'][0]:.3f}±{r['ign'][1]:.3f} {r['self'][0]:.3f}±{r['self'][1]:.3f} {r['ood'][0]:.3f}±{r['ood'][1]:.3f}  {d.get('ign','')} / {d.get('ood','')}")
