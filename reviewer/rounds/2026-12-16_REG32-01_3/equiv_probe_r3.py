"""REG32-01 р3, проверяющий: разностная проверка живых мутантов — мутант против неизменённого кода на одних входах.
  kid/reg32.py: все 12 ветвей, H 12, 40 шагов, сид 3, зерно 3240 — json без поля seconds;
  kid/reg32_read.py: (а) table() на 3000 случайных мирах (12 ветвей × 10 сидов; доли решённых 0–0,9 по ветвям, ρ 0/0,5, М2 связана
     с решённостью, first090 у решённых сидов, обрыв — случайно); (б) summary() + table() на мирах из json-жизней (решённость и first090
     из тех же миров) — путь через summary, как в задании; (в) печать show();
  make_pilot.py: тексты 31 задания при вызове без --mseed и с --mseed 3240 (план) и с --mseed 3250 (вне плана).
python3 equiv_probe_r3.py <id,id,…> → equiv_probe_r3.json (дописывает)"""
import copy, importlib.util, json, math, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src"); sys.path.insert(0, HERE)
from mutants_r3 import M
MD = {x["id"]: x for x in M}
OUTJ = os.path.join(HERE, "equiv_probe_r3.json")

def stage(tag, mut=None):
    root = os.path.join(HERE, "_tmp", "eq_" + tag); shutil.rmtree(root, ignore_errors=True); shutil.copytree(SRC, root)
    if mut:
        p = os.path.join(root, mut["file"]); s = open(p).read(); assert s.count(mut["old"]) == 1; open(p, "w").write(s.replace(mut["old"], mut["new"]))
    return root

def load(root, name):
    spec = importlib.util.spec_from_file_location(f"{name}_{abs(hash(root))}", os.path.join(root, "kid", name + ".py"))
    sys.path.insert(0, os.path.join(root, "kid")); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); sys.path.pop(0)
    return mod

def lives(root):
    """12 ветвей в отдельном процессе (модуль kid2 общий — не смешивать корни)."""
    code = ("import json, os, sys, tempfile; sys.path.insert(0, os.path.join(sys.argv[1], 'kid')); import reg32\n"
            "out = tempfile.mkdtemp(dir=os.environ.get('TMPDIR')); R = {}\n"
            "for a in reg32.ARMS: r = reg32.run((a, 3, 40, .3, 12, out, 3240)); r.pop('seconds', None); R[a] = r\n"
            "print(json.dumps(R, sort_keys=True))")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", TMPDIR=os.path.join(root, "_t")); os.makedirs(env["TMPDIR"], exist_ok=True)
    r = subprocess.run([sys.executable, "-c", code, root], capture_output=True, text=True, env=env, timeout=170)
    return json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}

def worlds(n, seed=7):
    """Сводки S (мимо summary) — разные доли решённых по ветвям, эффект у части ветвей, first090, обрыв."""
    from statistics import NormalDist
    ND = NormalDist(); rng = np.random.default_rng(seed); RD = load(SRC, "reg32_read"); ARMS = RD.ARMS; IX = {a: i for i, a in enumerate(ARMS)}
    from tstat import tq
    T975 = tq(.975, 9); out = []
    for _ in range(n):
        rho = float(rng.choice([0., .5])); q = rng.uniform(0, .9, 12) * (rng.random(12) < .8)
        w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
        thr = np.array([ND.inv_cdf(x) if x > 0 else -np.inf for x in q])[:, None]; sol = z < thr
        m2 = .6 * sol + rng.normal(0, rng.choice([.02, .1]), (12, 10)) + rng.normal(0, .05, 12)[:, None] * (rng.random() < .5)
        f0 = rng.integers(2, 21, size=(12, 10)) * 50000
        A = {a: {"solves": int(sol[i].sum()) >= 5, "seeds": list(range(90, 100)), "first090": [int(f0[i, j]) if sol[i, j] else None for j in range(10)],
                 "still_growing": int(rng.integers(0, 5)) if rng.random() < .3 else 0} for i, a in enumerate(ARMS)}
        P = {}
        for x, y in RD.PAIRS:
            d = m2[IX[x]] - m2[IX[y]]; mm = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
            P[f"{x}−{y}"] = {"M1_only_first": int((sol[IX[x]] & ~sol[IX[y]]).sum()), "M1_only_second": int((sol[IX[y]] & ~sol[IX[x]]).sum()), "M2": [round(mm, 4), round(mm - h, 4), round(mm + h, 4)]}
        out.append({"steps": 1000000, "arms": A, "pairs": P})
    return out

def life_json(RD, n=60, seed=11):
    """Миры из json-жизней: путь summary() → table(), как в задании сводки."""
    rng = np.random.default_rng(seed); out = []
    fr = lambda k: float(np.mean(np.arange(1000) < k)); LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13)
    for _ in range(n):
        q = rng.uniform(0, .9, 12) * (rng.random(12) < .8); R = {}
        for i, a in enumerate(RD.ARMS):
            for s in range(90, 100):
                solved = rng.random() < q[i]; k7 = int(rng.integers(900, 1000)) if solved else int(rng.integers(100, 600))
                ks = [min(999, max(0, int(k7 * (j + 1) / 20 + rng.integers(-60, 60)))) for j in range(20)]; ks[-1] = k7
                if rng.random() < .15: ks[14] = max(0, k7 - 30)
                c = [{"step": 50000 * (j + 1), "acc5": fr(min(999, k + 40)), "acc7": fr(k), "acc10": fr(k // 2)} for j, k in enumerate(ks)]
                f = {f"acc{L}": fr(int(rng.integers(300, 1000))) for L in LENS}; f["acc7"] = fr(k7)
                r = {"arm": a, "seed": s, "steps": 1000000, "lam": (1. if a.endswith("1") else .3) if a in ("reg", "regshuf", "regb", "reg1", "regshuf1", "regb1") else 0., "mseed": 3240,
                     "final": f, "guess": {f"guess{L}": g for L, g in zip(LENS, (.905, .5, .3, .2, .15, .13, .118, .115, .112))}, "curve": c,
                     "probe": {**{f"a{j}": {"acc": .5, "major": .1} for j in range(7)}, "bmod7": {"acc": .15, "major": .15}}, "data_hash": s, "init_hash": float(s), "seconds": 1.}
                R[(a, s)] = r
        out.append(R)
    return out

def main():
    ids = sys.argv[1].split(","); res = json.load(open(OUTJ)) if os.path.exists(OUTJ) else {}
    W = worlds(3000); orig_root = stage("ORIG"); RD0 = load(orig_root, "reg32_read"); LJ = life_json(RD0)
    T0 = [RD0.table(copy.deepcopy(S)) for S in W]; S0 = [RD0.summary(R, 3240) for R in LJ]
    L0 = None
    for i in ids:
        mut = MD[i]; root = stage(i, mut); rec = {"file": mut["file"], "note": mut["note"]}
        if mut["file"] == "kid/reg32.py":
            if L0 is None: L0 = lives(orig_root)
            L1 = lives(root); diff = [a for a in L0 if L0.get(a) != L1.get(a)] if "error" not in L1 else ["ошибка: " + L1["error"]]
            rec.update(differs_on=diff, keys={a: sorted(k for k in L0[a] if L0[a].get(k) != L1.get(a, {}).get(k)) for a in diff if a in L0})
        elif mut["file"] == "kid/reg32_read.py":
            RD1 = load(root, "reg32_read"); nd = 0; ex = None
            for S, t0 in zip(W, T0):
                try: t1 = RD1.table(copy.deepcopy(S))
                except Exception as e: t1 = {"error": repr(e)}
                if t1 != t0:
                    nd += 1; ex = ex or {"orig": {k: t0[k] for k in ("rows", "lam", "jobs", "faster", "machines")}, "mut": {k: t1.get(k) for k in ("rows", "lam", "jobs", "faster", "machines", "error")}}
            ns = 0; nshow = 0
            for R, s0 in zip(LJ, S0):
                try: s1 = RD1.summary(R, 3240)
                except Exception as e: s1 = {"error": repr(e)}
                ns += s1 != s0; nshow += (RD1.show(s1) if "error" not in s1 else "") != RD0.show(s0)
            rec.update(table_worlds=len(W), table_diff=nd, example=ex, summary_worlds=len(LJ), summary_diff=ns, show_diff=nshow)
        else:
            outs = {}
            for tag, args in (("без --mseed", []), ("--mseed 3240", ["--mseed", "3240"]), ("--mseed 3250 (вне плана)", ["--mseed", "3250"])):
                tx = []
                for r_ in (orig_root, root):
                    d = tempfile.mkdtemp(dir=os.path.join(HERE, "_tmp")); subprocess.run([sys.executable, os.path.join(r_, "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"), "a" * 40, d] + args, capture_output=True, text=True)
                    t = {}
                    for dp, _, fs in os.walk(d):
                        for f in fs: t[os.path.relpath(os.path.join(dp, f), d)] = open(os.path.join(dp, f)).read()
                    tx.append(t); shutil.rmtree(d, ignore_errors=True)
                outs[tag] = sorted(k for k in set(tx[0]) | set(tx[1]) if tx[0].get(k) != tx[1].get(k))
            rec.update(job_texts_differ=outs)
        shutil.rmtree(root, ignore_errors=True); res[i] = rec; print(i, json.dumps(rec, ensure_ascii=False)[:600], flush=True)
    shutil.rmtree(orig_root, ignore_errors=True); json.dump(res, open(OUTJ, "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
