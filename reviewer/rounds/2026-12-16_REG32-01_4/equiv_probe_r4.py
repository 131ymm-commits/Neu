"""REG32-01 р4, проверяющий: разностная проверка живых мутантов — мутант против неизменённого кода на одних входах.
kid/reg32_read.py: (а) table() на 4000 случайных сводках (12 ветвей × 10 сидов; доли решённых 0–0,9 по ветвям, ρ 0/0,5, М2 связана
  с решённостью, first090 у решённых сидов и иногда у нерешённых; у части миров добавка дошла до 0,9 раньше опоры на 2–4 точки у 2–6 сидов
  и позже у 0–2 — эффект скорости; обрыв — случайно); (б) summary() + table() + show() на 60 мирах из json-жизней — путь задания сводки.
make_pilot.py: тексты 31 задания (полный хеш-заглушка) — совпадают ли с исходным генератором.
python3 equiv_probe_r4.py <id,id,…> → equiv_probe_r4.json (дописывает)"""
import copy, importlib.util, json, math, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "_tmp", "src"); sys.path.insert(0, HERE)
from mutants_r4 import M
MD = {x["id"]: x for x in M}
OUTJ = os.path.join(HERE, "equiv_probe_r4.json")
SUBS = ("kid", "experiments/2026-12-16_REG32-01")


def stage(tag, mut=None):
    root = os.path.join(HERE, "_tmp", "eq_" + tag); shutil.rmtree(root, ignore_errors=True)
    for sub in SUBS: shutil.copytree(os.path.join(SRC, sub), os.path.join(root, sub))
    if mut:
        p = os.path.join(root, mut["file"]); s = open(p).read(); assert s.count(mut["old"]) == 1; open(p, "w").write(s.replace(mut["old"], mut["new"]))
    return root


def load(root, name):
    spec = importlib.util.spec_from_file_location(f"{name}_{abs(hash(root))}", os.path.join(root, "kid", name + ".py"))
    sys.path.insert(0, os.path.join(root, "kid")); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); sys.path.pop(0)
    return mod


def worlds(n, seed=7):
    from statistics import NormalDist
    ND = NormalDist(); rng = np.random.default_rng(seed); RD = load(SRC, "reg32_read"); ARMS = RD.ARMS; IX = {a: i for i, a in enumerate(ARMS)}
    sys.path.insert(0, os.path.join(SRC, "kid")); from tstat import tq
    T975 = tq(.975, 9); out = []
    for _ in range(n):
        rho = float(rng.choice([0., .5])); q = rng.uniform(0, .9, 12) * (rng.random(12) < .8)
        w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
        thr = np.array([ND.inv_cdf(x) if x > 0 else -np.inf for x in q])[:, None]; sol = z < thr
        m2 = .6 * sol + rng.normal(0, rng.choice([.02, .1]), (12, 10)) + rng.normal(0, .05, 12)[:, None] * (rng.random() < .5)
        f0 = rng.integers(2, 21, size=(12, 10)) * 50000
        reach = sol | (rng.random((12, 10)) < .1)           # иногда кривая дошла до 0,9, а итог ниже
        if rng.random() < .4:                                # эффект скорости у одной добавки: раньше опоры у 2–6 сидов, позже у 0–2
            x = str(rng.choice(list(RD.OPP))); y = RD.OPP[x]; ix, iy = IX[x], IX[y]
            reach[ix] = reach[iy] = reach[ix] | reach[iy] | (rng.random(10) < .6)
            order = rng.permutation(10); ne, nl = int(rng.integers(2, 7)), int(rng.integers(0, 3))
            for j in order[:ne]: f0[iy, j] = int(rng.integers(6, 21)) * 50000; f0[ix, j] = f0[iy, j] - int(rng.integers(2, 5)) * 50000
            for j in order[ne:ne + nl]: f0[ix, j] = int(rng.integers(6, 21)) * 50000; f0[iy, j] = f0[ix, j] - int(rng.integers(2, 5)) * 50000
        A = {a: {"solves": int(sol[i].sum()) >= 5, "M1_solved": int(sol[i].sum()), "n": 10, "seeds": list(range(90, 100)),
                 "first090": [int(f0[i, j]) if reach[i, j] else None for j in range(10)],
                 "still_growing": int(rng.integers(0, 5)) if rng.random() < .3 else 0} for i, a in enumerate(ARMS)}
        P = {}
        for x, y in RD.PAIRS:
            d = m2[IX[x]] - m2[IX[y]]; mm = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
            P[f"{x}−{y}"] = {"M1_only_first": int((sol[IX[x]] & ~sol[IX[y]]).sum()), "M1_only_second": int((sol[IX[y]] & ~sol[IX[x]]).sum()), "M2": [round(mm, 4), round(mm - h, 4), round(mm + h, 4)]}
        out.append({"steps": 1000000, "arms": A, "pairs": P})
    return out


def life_json(RD, n=60, seed=11):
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
    orig_root = stage("ORIG"); RD0 = load(orig_root, "reg32_read")
    W = LJ = T0 = S0 = None
    for i in ids:
        mut = MD[i]; root = stage(i, mut); rec = {"file": mut["file"], "note": mut["note"]}
        if mut["file"] == "kid/reg32_read.py":
            if W is None:
                W = worlds(4000); LJ = life_json(RD0); T0 = [RD0.table(copy.deepcopy(S)) for S in W]; S0 = [RD0.summary(R, 3240) for R in LJ]
            RD1 = load(root, "reg32_read"); nd = 0; ex = None; keys = {}
            for S, t0 in zip(W, T0):
                try: t1 = RD1.table(copy.deepcopy(S))
                except Exception as e: t1 = {"error": repr(e)}
                if t1 != t0:
                    nd += 1
                    for k_ in set(t0) | set(t1):
                        if t0.get(k_) != t1.get(k_): keys[k_] = keys.get(k_, 0) + 1
                    ex = ex or {"orig": {k: t0[k] for k in ("rows", "lam", "lam_b", "jobs", "faster", "row1")}, "mut": {k: t1.get(k) for k in ("rows", "lam", "lam_b", "jobs", "faster", "row1", "error")}}
            ns = 0; nshow = 0
            for R, s0 in zip(LJ, S0):
                try: s1 = RD1.summary(R, 3240)
                except Exception as e: s1 = {"error": repr(e)}
                ns += s1 != s0; nshow += (RD1.show(s1) if "error" not in s1 else "") != RD0.show(s0)
            rec.update(table_worlds=len(W), table_diff=nd, diff_keys=keys, example=ex, summary_worlds=len(LJ), summary_diff=ns, show_diff=nshow)
        else:
            tx = []
            for r_ in (orig_root, root):
                d = tempfile.mkdtemp(dir=os.path.join(HERE, "_tmp")); subprocess.run([sys.executable, os.path.join(r_, "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"), "a" * 40, d], capture_output=True, text=True)
                t = {}
                for dp, _, fs in os.walk(d):
                    for f in fs: t[os.path.relpath(os.path.join(dp, f), d)] = open(os.path.join(dp, f)).read()
                tx.append(t); shutil.rmtree(d, ignore_errors=True)
            rec.update(job_texts_differ=sorted(k for k in set(tx[0]) | set(tx[1]) if tx[0].get(k) != tx[1].get(k)))
        shutil.rmtree(root, ignore_errors=True); res[i] = rec; print(i, json.dumps(rec, ensure_ascii=False)[:700], flush=True)
    shutil.rmtree(orig_root, ignore_errors=True); json.dump(res, open(OUTJ, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
