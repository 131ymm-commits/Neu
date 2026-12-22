"""Сравнение ветвей KIDLAB с базой (разведка, без вердиктов; множественные сравнения не поправлены).
python3 kid/lab_compare.py <out.json> <база> <ветвь> [<ветвь> ...] [--repro]
Каждый аргумент — папка gha_out/<имя> с summary_s*.json и log_s*.jsonl (kid/lab.py) или «имя=папка1,папка2» —
ветвь, прогнанная по частям (половины сидов в разных заданиях; сид не может повториться).
Меры: незнание и самообман на длинах 1–3 (tests), самообман после температуры, 10 и 13 цифр (вне обучения),
забывание (последняя запись лога), медиана дня «все уроки открыты», трудные задачи на 1–3, 5 и 10 цифрах
и уровень угадывания на 10 цифрах (доля самого частого ответа в том же наборе, что строит lab.py).
Интервал разности с базой — точка ± 1,96·ст. откл. бутстрепа по сидам (4000 повторов, сиды групп независимо, как lab_summary.py).
--repro: вместо сравнения — проверка, что папки дают одни и те же числа по каждому сиду (один код, разные прогоны)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kid2 import FAM

KEY = [16, 17, 12, 4, 5, 22, 23, 15]  # a mod 7, (a+b) mod 9, a mod 11, сумма цифр, a mod 9, a ≡ b (mod 9), переносы, a+b ≥ 10^длины
SCAL = ("ign", "self", "self_T", "ood10", "ood13", "cheat10", "acc10_wrong", "acc10_right", "forget", "open")


def guess10():  # тот же набор 10 цифр, что в lab.py: rng 4242, по 150 примеров на задачу, задачи по порядку
    import kid2
    r10 = np.random.default_rng(4242)
    return [float(np.bincount(kid2.batch(r10, [f] * 150, nd=10)[1]).max() / 150) for f in range(len(FAM))]


def load(spec):
    name, ds = spec.split("=", 1) if "=" in spec else (os.path.basename(spec.rstrip("/")), spec)
    out = {}
    for p in sorted(p for d in ds.split(",") for p in glob.glob(os.path.join(d, "summary_s*.json"))):
        d = os.path.dirname(p); s = json.load(open(p)); seed = s["seed"]; f = s["final"]
        assert seed not in out, f"{name}: сид {seed} в двух частях"
        last = json.loads(open(os.path.join(d, f"log_s{seed}.jsonl")).read().strip().split("\n")[-1])
        r = {"ign": f["ign"], "self": f["self"], "self_T": f["self_T"], "ood10": f["ood10"], "forget": last["forget"],
             "open": s["day_all_open"] if s["day_all_open"] is not None else s["days"] + 1}
        for m in ("ood13", "cheat10", "acc10_wrong", "acc10_right"):
            if m in f: r[m] = f[m]
        assert len(f["ood10_per"]) == len(FAM), f"{d}: задач {len(f['ood10_per'])}, ожидалось {len(FAM)}"  # волны 1–3 шли с 16 задачами
        for k in KEY:
            r[f"ood10:{k}"] = f["ood10_per"][k]; r[f"ood5:{k}"] = f["per"][k][2]; r[f"ign:{k}"] = 1 - f["per"][k][0]
        out[seed] = r
    return name, out


from tstat import paired_t


def ci(a, b, rng):
    a, b = np.array(a, float), np.array(b, float); pt = a.mean() - b.mean()
    bs = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(4000)]
    s = float(np.std(bs)); pt = float(pt); return [round(pt, 4), round(pt - 1.96 * s, 4), round(pt + 1.96 * s, 4)]


def main():
    args = [a for a in sys.argv[1:] if a != "--repro"]; repro = "--repro" in sys.argv
    outp, dirs = args[0], args[1:]
    D = dict(load(d) for d in dirs); assert len(D) == len(dirs), "имена ветвей повторяются"
    names = list(D)
    if repro:
        res = {}
        for n in names[1:]:
            seeds = sorted(set(D[names[0]]) & set(D[n])); diff = {}
            for m in D[n][seeds[0]]:
                if all(m in D[names[0]][s] for s in seeds):
                    diff[m] = max(abs(D[n][s][m] - D[names[0]][s][m]) for s in seeds)
            res[f"{n} − {names[0]}"] = {"seeds": seeds, "max_abs_diff": diff}
            print(f"{n} против {names[0]}: сидов {len(seeds)}; наибольшее расхождение по сиду: "
                  + ", ".join(f"{m} {v:.2g}" for m, v in diff.items() if m in SCAL))
        json.dump(res, open(outp, "w"), ensure_ascii=False, indent=1); return
    rng = np.random.default_rng(0); base = names[0]; res = {}
    metrics = [m for m in D[base][next(iter(D[base]))] if all(m in r for n in names for r in D[n].values())]
    for n in names:
        rows = D[n]; vals = {m: [rows[s][m] for s in sorted(rows)] for m in metrics}
        res[n] = {"n": len(rows), "seeds": sorted(rows),
                  "mean": {m: round(float(np.mean(v)), 4) for m, v in vals.items()},
                  "sd": {m: round(float(np.std(v)), 4) for m, v in vals.items()},
                  "median_open": float(np.median(vals["open"]))}
        if n != base:
            res[n]["minus_base"] = {m: ci(vals[m], [D[base][s][m] for s in sorted(D[base])], rng) for m in metrics}
            common = sorted(set(rows) & set(D[base]))  # ERRORS № 402: парный t-интервал по общим сидам (ddof 1, t₀,₉₇₅); прежнее поле не меняется
            res[n]["minus_base_pt"] = {m: paired_t([rows[s][m] - D[base][s][m] for s in common]) for m in metrics}
            res[n]["n_paired"] = len(common)
    g = guess10(); res["_base"] = base; res["_key_tasks"] = {str(k): FAM[k][0] for k in KEY}; res["_guess10"] = g
    json.dump(res, open(outp, "w"), ensure_ascii=False, indent=1)
    show = [m for m in SCAL[:-1] if m in metrics]
    print(f"база: {base}; меры: незнание/самообман — длины 1–3, ood10/ood13 — вне обучения; разность с базой [95 %]")
    print(f"угадывание на 10 цифрах (самый частый ответ задачи), среднее по {len(g)} задачам: {np.mean(g):.3f}")
    for n in names:
        r = res[n]; line = f"{n:22s} n={r['n']:2d} " + " ".join(f"{m} {r['mean'][m]:.4f}" for m in show) + f" open {r['median_open']:.0f}"
        print(line)
        if n != base:
            print("    Δ " + "; ".join(f"{m} {r['minus_base'][m]}" for m in show + ["open"]))
            print(f"    Δ парный t (сидов {r['n_paired']}; № 402) " + "; ".join(f"{m} {r['minus_base_pt'][m]}" for m in show + ["open"]))
    print("трудные задачи (среднее по сидам): 10 цифр / 5 цифр / незнание на 1–3")
    for k in KEY:
        print(f"  {FAM[k][0]:28s} угадывание {g[k]:.3f} | " + " ".join(
            f"{n}={res[n]['mean'][f'ood10:{k}']:.3f}/{res[n]['mean'][f'ood5:{k}']:.3f}/{res[n]['mean'][f'ign:{k}']:.3f}" for n in names))
        for n in names[1:]:
            print(f"      Δ {n}: ood10 {res[n]['minus_base'][f'ood10:{k}']}  5 цифр {res[n]['minus_base'][f'ood5:{k}']}  незнание {res[n]['minus_base'][f'ign:{k}']}")


if __name__ == "__main__":
    main()
