"""GENOME, пост-хок (написан после исходов Z1–Z13; вердиктов не меняет): интервалы для буфера мутаций и ход потерь копий.
python3 kid/genome_post.py --dir gha_out/kgen_sum --logs gha_out   — на раннере (json разбора kgen_sum и журналы заданий kgen_*)
python3 kid/genome_post.py --selftest                              — проверка на заглушках с известным ответом
1. Буфер мутаций по сидам: b_X(сид) = X(сид) − X_mut(сид) — потеря от мутаций у ветви X; меры — прежние 24 задачи на 10 цифрах
   и R (5 новых задач, длины 4–7). Парные разности по 10 общим сидам: b_dup − b_пилот (к Z3), b_dup − b_grow (к Z13), 95 % парный t.
2. Фракционирование: по номеру события потери копий (1 … 14) — max|ΔP| на зонде и порог расхождения div_cut, медиана и наибольшее по сидам.
3. Сжатие на одну копию: прежние / новые (4–7), среднее по сидам и копиям A, B."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dup_compare import rseed, paired

BUF = (("dup", "g_dup_mut"), ("pilot", "g_mut"), ("grow", "g_grow_mut"))


def old10(r):
    return dict(zip(r["seeds"], [float(x) for x in r["old_with"]["ood10"]]))


def buffers(J):
    out = {}
    for name, f in (("старые 10", old10), ("R", rseed)):
        b = {}
        for x, xm in BUF:
            a, m = f(J[x]), f(J[xm]); b[x] = {s: a[s] - m[s] for s in sorted(set(a) & set(m))}
        out[name] = {"b": {x: float(np.mean(list(v.values()))) for x, v in b.items()},
                     "dup−pilot": paired(b["dup"], b["pilot"]), "dup−grow": paired(b["dup"], b["grow"]), "grow−pilot": paired(b["grow"], b["pilot"])}
    return out


def frac_events(logdir, arm):
    ev = {}
    for f in sorted(glob.glob(os.path.join(logdir, f"kgen_{arm}_[abc]", "log_s*.jsonl"))):
        k = 0
        for line in open(f):
            for e in json.loads(line).get("genome", []):
                if e["type"] == "frac": k += 1; ev.setdefault(k, []).append((e["maxdP"], e["div_cut"], e["left"]))
    return {k: {"seeds": len(v), "maxdP_med": float(np.median([a for a, _, _ in v])), "maxdP_max": float(max(a for a, _, _ in v)),
                "div_cut_med": float(np.median([c for _, c, _ in v])), "left_med": float(np.median([l for _, _, l in v]))} for k, v in sorted(ev.items())}


def collapse(J, arm):
    rows = J[arm].get("genome") or J[arm].get("dup") or []
    rows = [r for r in rows if "A_old" in r]
    if not rows: return None
    f = lambda k: float(np.mean([r[k] for r in rows]))
    return {"целиком": (f("full_old"), f("full_new47")), "одна копия": ((f("A_old") + f("B_old")) / 2, (f("A_new47") + f("B_new47")) / 2), "сидов": len(rows)}


def report(J, logdir):
    out = {"buffer": buffers(J), "frac": {}, "collapse": {}}
    print("1. Буфер мутаций: потеря от мутаций b = X − X_mut (среднее по сидам); парные разности, 95 % (минус — копии теряют меньше, т. е. буферят):")
    for name, r in out["buffer"].items():
        print(f"  {name}: b(пилот) {r['b']['pilot']:+.4f}, b(dup) {r['b']['dup']:+.4f}, b(grow) {r['b']['grow']:+.4f}")
        for k in ("dup−pilot", "dup−grow", "grow−pilot"):
            p = r[k]; print(f"    b {k}: {p['diff']:+.4f} [{p.get('lo', float('nan')):+.4f}; {p.get('hi', float('nan')):+.4f}], сидов {p['n']}")
    if logdir:
        for arm in ("frac_div", "frac_rand"):
            e = frac_events(logdir, arm); out["frac"][arm] = e
            print(f"\n2. {arm}: событие → max|ΔP| медиана / наибольшее по сидам; порог расхождения (медиана); пар осталось (медиана)")
            for k, v in e.items():
                print(f"  {k:2d}: {v['maxdP_med']:.3f} / {v['maxdP_max']:.3f}; div_cut {v['div_cut_med']:.3f}; пар {v['left_med']:.0f}; сидов {v['seeds']}")
    print("\n3. Сжатие на одну копию (прежние / новые 4–7): целиком → одна копия (среднее по A и B):")
    for arm in ("dup", "g_dup_mut", "g_ssd_imp", "g_ssd_rand", "g_ssd_drip", "g_frac_div", "g_frac_rand"):
        c = collapse(J, arm); out["collapse"][arm] = c
        if c: print(f"  {arm:12s}: {c['целиком'][0]:.3f} / {c['целиком'][1]:.3f} → {c['одна копия'][0]:.3f} / {c['одна копия'][1]:.3f}; сидов {c['сидов']}")
    return out


def selftest():
    import tempfile
    rng = np.random.default_rng(5); seeds = list(range(90, 100)); ok = True
    def arm(old, r):
        return {"seeds": seeds, "old_with": {"ood10": (old + rng.normal(0, 1e-3, 10)).tolist()},
                "real47": {t: (np.full(10, r) + rng.normal(0, 1e-3, 10)).tolist() for t in ("dot", "c00", "c01", "c10", "c11")}}
    J = {"dup": arm(.90, .50), "g_dup_mut": arm(.80, .44), "pilot": arm(.86, .39), "g_mut": arm(.74, .30), "grow": arm(.90, .60), "g_grow_mut": arm(.78, .47)}
    b = buffers(J)["старые 10"]
    for k, want in (("dup−pilot", -.02), ("dup−grow", -.02), ("grow−pilot", 0.)):
        p = b[k]; good = abs(p["diff"] - want) < .003 and p["lo"] <= p["diff"] <= p["hi"]; ok &= good
        print(("OK  " if good else "ПРОВАЛ ") + f"буфер {k}: {p['diff']:+.4f} (ждём {want:+.2f})")
    d = tempfile.mkdtemp(prefix="gpost_")
    for part, s, evs in (("a", 90, [(.1, .2, 76), (.5, .3, 65)]), ("b", 94, [(.3, .4, 76), (.9, .5, 65)])):
        os.makedirs(os.path.join(d, f"kgen_frac_div_{part}"))
        with open(os.path.join(d, f"kgen_frac_div_{part}", f"log_s{s}.jsonl"), "w") as f:
            f.write(json.dumps({"day": 1}) + "\n")
            for a, c, l in evs: f.write(json.dumps({"day": 2, "genome": [{"type": "frac", "maxdP": a, "div_cut": c, "left": l}]}) + "\n")
    e = frac_events(d, "frac_div")
    good = e[1]["maxdP_med"] == .2 and e[2]["maxdP_max"] == .9 and e[2]["left_med"] == 65 and e[1]["seeds"] == 2; ok &= good
    print(("OK  " if good else "ПРОВАЛ ") + f"события потерь из журналов: {e}")
    print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    d = sys.argv[sys.argv.index("--dir") + 1]; logs = sys.argv[sys.argv.index("--logs") + 1] if "--logs" in sys.argv else None
    J = {k: json.load(open(os.path.join(d, f"{k}.json"))) for k in ("pilot", "dup", "grow", "g_mut", "g_dup_mut", "g_grow_mut", "g_ssd_imp", "g_ssd_rand", "g_ssd_drip", "g_frac_div", "g_frac_rand")}
    out = report(J, logs)
    json.dump(out, open(os.path.join(sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else d, "genome_post.json"), "w"), ensure_ascii=False, indent=1)
