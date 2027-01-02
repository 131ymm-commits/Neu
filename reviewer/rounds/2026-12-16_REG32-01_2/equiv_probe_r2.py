"""REG32-01 р2, проверяющий: дифференциальный зонд живых мутантов — меняет ли мутант поведение при плановом вызове.
python3 equiv_probe_r2.py <вывод.json> <id,id,…>
reg32.py: run() всех 12 ветвей (сид 3, 40 шагов, H 12, зерно 3240) и main как в задании (--arm endmark --seeds 5-5 --steps 3 --mseed 3240,
          H 12 — ради счёта); json без seconds — мутант против исходного кода. Отдельно — main без --mseed (вне плана).
reg32_read.py: summary() и show() на мире настоящей формы (12 ветвей × 10 сидов, неравные числа, поля probe_prev/conf/self, зерно 3250,
          у части сидов длина 7 ≥ 0,9 на кривой при итоге ниже 0,9).
make_pilot.py: тексты всех 31 заданий генератора — мутант против исходного."""
import json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from run_mut_r2 import stage, ENV, R32, RR, MP
from mutants_r2 import M
MID = {x["id"]: x for x in M}

PROBE32 = r'''
import json, os, sys, subprocess
sys.path.insert(0, "kid"); import reg32
out = os.path.join(os.environ["TMPDIR"], "p"); os.makedirs(out, exist_ok=True); R = {}
for arm in reg32.ARMS: r = reg32.run((arm, 3, 40, .3, 12, out, 3240)); r.pop("seconds", None); R[arm] = r
o2 = os.path.join(os.environ["TMPDIR"], "m"); os.makedirs(o2, exist_ok=True)
subprocess.run([sys.executable, "kid/reg32.py", o2, "--arm", "endmark", "--seeds", "5-5", "--steps", "3", "--H", "12", "--mseed", "3240"], check=True, capture_output=True)
j = json.load(open(os.path.join(o2, "endmark_s5.json"))); j.pop("seconds", None); R["main_endmark"] = j
o3 = os.path.join(os.environ["TMPDIR"], "n"); os.makedirs(o3, exist_ok=True)
subprocess.run([sys.executable, "kid/reg32.py", o3, "--arm", "base", "--seeds", "5-5", "--steps", "3", "--H", "12"], check=True, capture_output=True)
j = json.load(open(os.path.join(o3, "base_s5.json"))); j.pop("seconds", None); R["_вне_плана_main_без_mseed"] = j
print(json.dumps(R, sort_keys=True))
'''

PROBERD = r'''
import json, sys
import numpy as np
sys.path.insert(0, "kid"); import reg32_read as RD
ARMS = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1")
HEADS = {"reg": "a", "regshuf": "a", "regb": "ab", "reg1": "a", "regshuf1": "a", "regb1": "ab"}
LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13); rng = np.random.default_rng(7); R = {}
def k(x): return float(np.mean(np.arange(1000) < int(round(x * 1000))))
for ai, arm in enumerate(ARMS):
    for s in range(90, 100):
        a7 = float(rng.uniform(.2, .99)); c = []
        for i, st in enumerate(range(50000, 1000001, 50000)):
            v = a7 * (i + 1) / 20 + float(rng.uniform(-.05, .05))
            c.append({"step": st, "acc5": k(min(.99, v + .1)), "acc7": k(max(0., min(.99, v))), "acc10": k(max(0., v - .2))})
        if s % 3 == 0: c[12]["acc7"] = k(.93)  # кривая дошла до 0,9, итог может быть ниже
        f = {f"acc{L}": k(float(rng.uniform(.2, .99))) for L in LENS}; f["acc7"] = c[-1]["acc7"]
        r = {"arm": arm, "seed": s, "steps": 1000000, "lam": (1.0 if arm.endswith("1") else .3) if arm in HEADS else 0., "mseed": 3250,
             "final": f, "guess": {f"guess{L}": [.905, .5, .3, .2, .15, .13, .118, .115, .112][j] for j, L in enumerate(LENS)}, "curve": c,
             "probe": {**{f"a{q}": {"acc": round(float(rng.uniform(.1, 1)), 4), "major": .11} for q in range(7)}, "bmod7": {"acc": round(float(rng.uniform(.14, .6)), 4), "major": .15}},
             "probe_prev": {**{f"a{q}": {"acc": round(float(rng.uniform(.1, 1)) ** 2, 4), "major": .11} for q in range(7)}, "bmod7": {"acc": round(float(rng.uniform(.14, .6)) ** 3, 4), "major": .15}},
             "conf": {f"conf{L}": float(rng.uniform(.3, 1)) for L in LENS}, "self": {f"self{L}": float(rng.normal(0, .05)) ** 3 * 50 for L in LENS},
             "data_hash": 1000 + s, "init_hash": 7. * s, "seconds": float(rng.uniform(4000, 6000))}
        if arm in HEADS: r["heads"] = {**{f"a{q}": round(float(rng.uniform(.2, 1)), 3) for q in range(7)}, **({"bmod7": round(float(rng.uniform(.1, .9)), 3)} if "b" in HEADS[arm] else {})}
        R[(arm, s)] = r
S = RD.summary(R); print(json.dumps({"S": S, "show": RD.show(S)}, sort_keys=True, ensure_ascii=False, default=str))
'''


def probe(mid):
    x = MID.get(mid); root, env = stage("Z_" + (mid or "ORIG"), x)
    f = x["file"] if x else None; res = {}
    try:
        if f in (None, R32):
            r = subprocess.run([sys.executable, "-c", PROBE32], cwd=root, env=env, capture_output=True, text=True, timeout=170)
            res["reg32"] = json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-400:]}
        if f in (None, RR):
            r = subprocess.run([sys.executable, "-c", PROBERD], cwd=root, env=env, capture_output=True, text=True, timeout=60)
            res["read"] = json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-400:]}
        if f in (None, MP):
            o = os.path.join(root, "_jobs")
            r = subprocess.run([sys.executable, MP, "a" * 40, o], cwd=root, env=env, capture_output=True, text=True, timeout=60)
            res["gen"] = {os.path.relpath(os.path.join(dp, n), o): open(os.path.join(dp, n)).read() for dp, _, fs in os.walk(o) for n in fs} if r.returncode == 0 else {"error": r.stderr[-400:]}
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return res


def diff(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for key in sorted(set(a) | set(b), key=str):
            if key not in a or key not in b: out.append(f"{path}/{key}: только в {'мутанте' if key in b else 'исходном'}")
            else: out += diff(a[key], b[key], f"{path}/{key}")
        return out
    return [] if a == b else [f"{path}: {str(a)[:60]} → {str(b)[:60]}"]


def main():
    out, ids = sys.argv[1], sys.argv[2].split(",")
    base = probe(None); log = {}
    for mid in ids:
        r = probe(mid); part = {"kid/reg32.py": "reg32", "kid/reg32_read.py": "read", MP: "gen"}[MID[mid]["file"]]
        d = diff(base[part], r[part]); plan = [x for x in d if "_вне_плана" not in x]
        log[mid] = {"note": MID[mid]["note"], "changes_plan": bool(plan), "n_diff": len(d), "diff": d[:12]}
        print(mid, "МЕНЯЕТ" if plan else ("вне плана" if d else "эквивалентен"), MID[mid]["note"], "|", "; ".join(d[:4]), flush=True)
    json.dump(log, open(out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
