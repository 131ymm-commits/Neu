"""MATMUL-2: разбор пилота (и потом теста) — малыш g7_msb_df с уроками матриц (KID_TASKS=matmul) против архива без них.
python3 kid/matmul2_read.py ПАПКИ_С_МАТРИЦАМИ... --base ПАПКА_АРХИВА [--json out.json]
Читает summary_s*.json и log_s*.jsonl из kid/lab.py. Задачи 0–23 — прежние, 24–28 — новые (строка на столбец, 4 клетки 2×2).
Печатает: дни открытия и освоения новых задач, итог по новым задачам (решено = точность ≥ 0,9 на обычном тесте),
точность по длинам (mm_len), динамику через каждые 25 дней, прежние 24 задачи против архива (незнание, самообман, 10 и 13 цифр),
раздел 7 — удвоение мозга (DUP, kid/dup.py), раздел 8 — имитации удвоений генома (GENOME, kid/genome.py), если они были, и мощность сравнения «с матрицами против без» для наименьших интересных эффектов (симуляция t-критерия Уэлча на разбросе пилота и архива).
"""
import glob, json, os, sys
import numpy as np

NEW = list(range(24, 29)); OLD = list(range(24))
NAMES = ["dot", "c00", "c01", "c10", "c11"]


def load(dirs):
    out = []
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "summary_s*.json"))):
            s = json.load(open(p)); lp = os.path.join(d, f"log_s{s['seed']}.jsonl")
            s["log"] = [json.loads(l) for l in open(lp)] if os.path.exists(lp) else []
            out.append(s)
    return sorted(out, key=lambda s: s["seed"])


def old_stats(s):
    f = s["final"]; per = f["per"]
    return {"ign": float(np.mean([1 - per[i][0] for i in OLD])), "self": float(np.mean([per[i][1] for i in OLD])),
            "ood10": float(np.mean([f["ood10_per"][i] for i in OLD])), "ood13": float(np.mean([f["ood13_per"][i] for i in OLD]))}


def welch_power(d, sa, sb, na, nb, alpha=.05, sims=20000, rng=None):
    """Мощность двустороннего t-критерия Уэлча (оценка Монте-Карло, нормальные выборки) для разности средних d."""
    rng = rng or np.random.default_rng(7)
    a = rng.normal(0, sa, (sims, na)); b = rng.normal(d, sb, (sims, nb))
    va, vb = a.var(1, ddof=1) / na, b.var(1, ddof=1) / nb; t = (b.mean(1) - a.mean(1)) / np.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (na - 1) + vb ** 2 / (nb - 1))
    # порог t по df: квантиль Стьюдента через симуляцию не нужен — берём табличный приближённо (Корниш — Фишер для t)
    z = 1.959963984540054; g1 = (z ** 3 + z) / 4; g2 = (5 * z ** 5 + 16 * z ** 3 + 3 * z) / 96
    crit = z + g1 / df + g2 / df ** 2
    return float((np.abs(t) > crit).mean())


def main():
    args = sys.argv[1:]; base = None; jout = None
    if "--base" in args:  # одна или несколько папок базы — до следующего ключа
        i = args.index("--base"); j = i + 1
        while j < len(args) and not args[j].startswith("--"): j += 1
        base = args[i + 1:j]; del args[i:j]
    if "--json" in args: i = args.index("--json"); jout = args[i + 1]; del args[i:i + 2]
    runs = load(args); res = {"seeds": [s["seed"] for s in runs]}
    print(f"сидов с матрицами: {len(runs)} — {res['seeds']}")
    assert runs and all(len(s["final"]["per"]) == 29 for s in runs), "ожидались 29 задач"
    # 1. открытие и освоение
    print("\n1. Дни открытия новых задач (ступень открывается, когда прошлая ≥ 0,9 или прошло 15 дней):")
    rows = []
    for s in runs:
        u = s["unlock_days"]; op = [u[k - 1] if k - 1 < len(u) else None for k in NEW]  # u[k-1] — день, после которого открыта задача k; None — не открыта
        stay = [op[i + 1] - op[i] if op[i + 1] is not None and op[i] is not None else None for i in range(4)]
        rows.append({"seed": s["seed"], "open": op, "days_in_stage": stay, "all_open": s["day_all_open"]})
        print(f"  сид {s['seed']}: открыты на днях {op}; дней на ступени 24–27 {stay} (15 — не освоил за срок); все открыты {s['day_all_open']}")
    res["unlock"] = rows
    # 2. итог по новым задачам
    print("\n2. Итог по новым задачам (точность обычного теста; самообман; 10 и 13 цифр):")
    fin = {n: {"acc": [], "self": [], "ood10": [], "ood13": []} for n in NAMES}
    for s in runs:
        f = s["final"]
        for n, k in zip(NAMES, NEW):
            fin[n]["acc"].append(f["per"][k][0]); fin[n]["self"].append(f["per"][k][1])
            fin[n]["ood10"].append(f["ood10_per"][k]); fin[n]["ood13"].append(f["ood13_per"][k])
    for n in NAMES:
        a = np.array(fin[n]["acc"]); print(f"  {n}: решено (≥0,9) {int((a >= .9).sum())} из {len(a)}; точность {np.round(a, 3).tolist()}; "
                                         f"самообман ср. {np.mean(fin[n]['self']):.3f}; 10 цифр ср. {np.mean(fin[n]['ood10']):.3f}; 13 цифр ср. {np.mean(fin[n]['ood13']):.3f}")
    res["final_new"] = fin
    # 3. по длинам
    print("\n3. Точность по длинам (mm_len, 200 примеров ровно этой длины; угадывание ≈ 0,1):")
    lens = ["1", "2", "3", "4", "5", "6", "7", "10", "13"]; ml = {}
    for n, k in zip(NAMES, NEW):
        m = np.array([[s["final"]["mm_len"][str(k)][L] for L in lens] for s in runs]); ml[n] = m.tolist()
        print(f"  {n}: " + "  ".join(f"{L}:{v:.2f}" for L, v in zip(lens, m.mean(0))) + f"   (мин. по сидам на 13: {m[:, -1].min():.2f})")
    res["mm_len"] = ml
    # мера после пилота: настоящие матрицы — длины 4–7 (на 1–3 цифрах клетки 2×2 вырождены); решено = среднее 4–7 ≥ 0,9
    print("\n3б. Настоящие длины 4–7 (среднее по длинам у каждого сида; решено — ≥ 0,9):")
    real = {}
    for n, k in zip(NAMES, NEW):
        v = np.array([np.mean([s["final"]["mm_len"][str(k)][L] for L in ("4", "5", "6", "7")]) for s in runs]); real[n] = v.tolist()
        print(f"  {n}: среднее по сидам {v.mean():.4f}; решено {int((v >= .9).sum())} из {len(v)}; по сидам {np.round(v, 3).tolist()}")
    res["real47"] = real
    curve = {}
    for s in runs:
        for r in s["log"]:
            if "mm_len" in r: curve.setdefault(r["day"], []).append([np.mean([r["mm_len"][str(k)][L] for L in ("4", "5", "6", "7")]) for k in NEW])
    if curve:
        print("\n3в. Кривая на длинах 4–7 по журналу (раз в 100 дней; среднее по сидам; день: dot c00 c01 c10 c11):")
        for d in sorted(curve):
            print(f"  день {d:4d} (сидов {len(curve[d])}): " + " ".join(f"{x:.3f}" for x in np.mean(curve[d], 0)))
        res["curve47"] = {str(d): np.mean(v, 0).tolist() for d, v in curve.items()}
    if all("mm_struct" in s["final"] for s in runs):  # структурированные входы (с 14.12, после пилота): rep — повторы, one — одна ненулевая цифра, short — 4 цифры с ведущими нулями
        print("\n3а. Структурированные входы (среднее по сидам; rep — все цифры одинаковы, one — одна ненулевая цифра, short — числа < 10⁴ с ведущими нулями):")
        kinds = [f"{k}{L}" for L in (7, 10, 13) for k in ("rep", "one", "short")]; mst = {}
        for n, k in zip(NAMES, NEW):
            m = np.array([[s["final"]["mm_struct"][str(k)][q] for q in kinds] for s in runs]); mst[n] = m.tolist()
            print(f"  {n}: " + "  ".join(f"{q}:{v:.2f}" for q, v in zip(kinds, m.mean(0))))
        res["mm_struct"] = mst
    # 4. динамика
    print("\n4. Динамика новых задач (точность обычного теста; среднее по сидам; день: dot c00 c01 c10 c11):")
    days = sorted({r["day"] for s in runs for r in s["log"] if "per" in r}); dyn = {}
    for d in days:
        v = [[r["per"][k][0] for k in NEW] for s in runs for r in s["log"] if r["day"] == d and "per" in r]
        if v: dyn[d] = np.mean(v, 0).tolist()
    for d in [x for x in days if x % 100 == 0 or x in (25, 50, 75, 125, 150, 175, 200, 250)]:
        if d in dyn: print(f"  день {d:4d}: " + " ".join(f"{x:.2f}" for x in dyn[d]))
    res["dyn"] = {str(k): v for k, v in dyn.items()}
    # 5. прежние 24 задачи против архива
    mo = {k: np.array([old_stats(s)[k] for s in runs]) for k in ("ign", "self", "ood10", "ood13")}
    print("\n5. Прежние 24 задачи (с матрицами):")
    for k, v in mo.items(): print(f"  {k}: ср. {v.mean():.4f}, ст. откл. {v.std(ddof=1):.4f}")
    res["old_with"] = {k: v.tolist() for k, v in mo.items()}
    if base:
        bs = load(base); mb = {k: np.array([old_stats(s)[k] for s in bs]) for k in ("ign", "self", "ood10", "ood13")}  # тот же расчёт по per, что у плеча с матрицами
        print(f"  база ({' '.join(base)}, {len(bs)} сидов):")
        for k, v in mb.items():
            print(f"  {k}: ср. {v.mean():.4f}, ст. откл. {v.std(ddof=1):.4f}; разность (с − без) {mo[k].mean() - v.mean():+.4f}")
        res["old_base"] = {k: v.tolist() for k, v in mb.items()}
        # 6. мощность: наименьшие интересные эффекты — забывание прежних задач
        print("\n6. Мощность сравнения прежних задач «с матрицами против без» (Уэлч, α = 0,05 двусторонний, оценка Монте-Карло 20 000):")
        pw = {}
        for k, effs in (("ood10", (.005, .01, .02)), ("ood13", (.005, .01, .02)), ("ign", (.0025, .005, .01))):
            sa, sb = mb[k].std(ddof=1), mo[k].std(ddof=1); s_ = max(sa, sb)
            for n in (10, 20, 30):
                for e in effs:
                    p = welch_power(e, s_, s_, n, n); pw[f"{k}_d{e}_n{n}"] = p
                    print(f"  {k}: эффект {e}, ст. откл. {s_:.4f} (большее из двух), сидов {n}+{n}: мощность {p:.2f}")
        res["power"] = pw
    # 7. DUP — удвоение мозга (kid/dup.py; docs/2026-12-14_kid_dup.md): копии последнего удвоения, сжатие на копию, контроль «новые нейроны»
    if any("dup" in s["final"] for s in runs):
        print("\n7. Удвоение (DUP): дни удвоения, проверка функции, расхождение копий, плоский канал, сжатие на копию A / B:")
        nf = lambda d: float(np.mean(list(d["new47"].values())))
        rows = []; neo = 0
        for s in runs:
            dd = s["final"]["dup"]; mx = [r["dup"]["maxdP"] for r in s["log"] if "dup" in r]
            row = {"seed": s["seed"], "days": dd["days"], "H": dd["H"], "maxdP": max(mx) if mx else None, "full_old": dd.get("full", {}).get("old"),
                   "full_new47": nf(dd["full"]) if "full" in dd else None}
            if "A" in dd:
                row.update({k: dd[k] for k in ("wdiv", "sdiv")}); row["canc_mean"], row["canc_max"] = dd["canc"]
                for nm in ("A", "B"): row[f"{nm}_old"] = dd[nm]["old"]; row[f"{nm}_new47"] = nf(dd[nm])
                do = {nm: row["full_old"] - row[f"{nm}_old"] for nm in "AB"}; dn = {nm: row["full_new47"] - row[f"{nm}_new47"] for nm in "AB"}
                keep_old = lambda x: do[x] <= .05 and dn[x] >= .2; keep_new = lambda x: dn[x] <= .05 and do[x] >= .2
                row["neo"] = bool((keep_old("A") and keep_new("B")) or (keep_old("B") and keep_new("A"))); neo += row["neo"]
                print(f"  сид {s['seed']}: удвоения на днях {dd['days']} → H {dd['H']}; max|ΔP| {row['maxdP']:.1e}; расхождение входов {row['wdiv']:.3e}, состояний {row['sdiv']:.3e}; "
                      f"канал ср. {row['canc_mean']:.2f} наиб. {row['canc_max']:.2f}; целиком: старые {row['full_old']:.3f}, новые 4–7 {row['full_new47']:.3f}; "
                      f"копия A: {row['A_old']:.3f} / {row['A_new47']:.3f}; копия B: {row['B_old']:.3f} / {row['B_new47']:.3f}; неофункц. {row['neo']}")
            elif "old_only" in dd:
                row["oo_old"] = dd["old_only"]["old"]; row["oo_new47"] = nf(dd["old_only"])
                print(f"  сид {s['seed']}: рост на днях {dd['days']} → H {dd['H']}; max|ΔP| {row['maxdP']:.1e}; целиком: старые {row['full_old']:.3f}, новые 4–7 {row['full_new47']:.3f}; "
                      f"только старые нейроны: {row['oo_old']:.3f} / {row['oo_new47']:.3f}")
            else: print(f"  сид {s['seed']}: удвоения не было (ступень не открыта)")
            rows.append(row)
        if any("A" in s["final"]["dup"] for s in runs):
            print(f"  неофункционализация (одна копия держит старое и теряет новое ≥ 0,2, другая наоборот): {neo} сидов из {len(runs)}")
        res["dup"] = rows
        if base:  # до удвоения жизнь та же, что у базы с тем же сидом (если база — тот же малыш без удвоения): бит в бит по журналу
            bl = {s["seed"]: s["log"] for s in load(base)}; same = []
            for s in runs:
                if s["seed"] in bl and s["final"]["dup"]["days"]:
                    d0 = s["final"]["dup"]["days"][0]
                    # без ключей, которых нет в коде пилота (834cf39e): mm_len раз в 100 дней добавлен в f68afe48, dup — в edee6730
                    drop = lambda r: json.dumps({k: v for k, v in r.items() if k not in ("dup", "mm_len")}, sort_keys=True)
                    a = [drop(r) for r in s["log"][:d0]]; b = [drop(r) for r in bl[s["seed"]][:d0]]
                    same.append((s["seed"], a == b))
            print(f"  журнал до дня удвоения совпадает с базой того же сида бит в бит: {sum(x for _, x in same)} из {len(same)} {same}")
            res["predup_same"] = same
    # 8. GENOME — имитации удвоений генома (kid/genome.py; docs/2026-12-14_kid_genome.md)
    if any("genome" in s["final"] for s in runs):
        print("\n8. Геном (GENOME): события, пары, «экспрессия», канал, сжатие на копию, мутации, связность сохранённых генов:")
        rows = []
        for s in runs:
            g = s["final"]["genome"]; ev = g["events"]; cnt = {}
            for e in ev: cnt[e["type"]] = cnt.get(e["type"], 0) + 1
            fo, fn = float(np.mean(g["full"]["old"])), float(np.mean(list(g["full"]["new47"].values())))
            row = {"seed": s["seed"], "H": g["H"], "pairs": g["pairs"], "events": cnt, "maxdP": max([e["maxdP"] for e in ev] + [0.]), "full_old": fo, "full_new47": fn}
            if "knocked" in g: row["knocked"] = g["knocked"]
            msg = f"  сид {s['seed']}: H {g['H']}, пар {g['pairs']}, события {cnt}, max|ΔP| {row['maxdP']:.1e}; целиком: старые {fo:.3f}, новые 4–7 {fn:.3f}"
            if g["pairs"]:
                row["expr_div"] = float(np.mean(g["expr_div"])); row["canc_mean"], row["canc_max"] = g["canc"]
                full = np.array(g["full"]["old"] + list(g["full"]["new47"].values()))
                ab = {nm: np.array(g[nm]["old"] + list(g[nm]["new47"].values())) for nm in "AB"}
                for nm in "AB": row[f"{nm}_old"] = float(np.mean(g[nm]["old"])); row[f"{nm}_new47"] = float(np.mean(list(g[nm]["new47"].values())))
                # задача «у одной копии»: сжатие на неё держит задачу (падение ≤ 0,05), на другую — теряет (≥ 0,2); по всем 29 задачам
                exA = int(((full - ab["A"] <= .05) & (full - ab["B"] >= .2)).sum()); exB = int(((full - ab["B"] <= .05) & (full - ab["A"] >= .2)).sum())
                row["excl_A"], row["excl_B"] = exA, exB
                msg += (f"; экспрессия {row['expr_div']:.3f}; канал {row['canc_mean']:.2f}/{row['canc_max']:.2f}; копия A {row['A_old']:.3f}/{row['A_new47']:.3f}, "
                        f"B {row['B_old']:.3f}/{row['B_new47']:.3f}; задач только у A {exA}, только у B {exB}")
                if "conn0" in g:
                    c0 = np.array(g["conn0"]); kept = sorted({l for l in g["pair_labels"] if l < 1000})
                    row["conn_kept"] = float(c0[kept].mean()) if kept else None; row["conn_all"] = float(c0.mean())
                    msg += f"; связность сохранённых {row['conn_kept']:.3f} против всех {row['conn_all']:.3f}"
            if "knocked" in g: msg += f"; выключено связей {g['knocked']:.3f}"
            print(msg); rows.append(row)
        res["genome"] = rows
        if base:  # до первого события генома (или удвоения) жизнь та же, что у базы того же сида
            bl = {s["seed"]: s["log"] for s in load(base)}; same = []
            for s in runs:
                firsts = [e["day"] for e in s["final"]["genome"]["events"]] + [r["day"] for r in s["log"] if "dup" in r]
                if s["seed"] in bl and firsts:
                    d0 = min(firsts); drop = lambda r: json.dumps({k: v for k, v in r.items() if k not in ("dup", "mm_len", "genome")}, sort_keys=True)
                    same.append((s["seed"], [drop(r) for r in s["log"][:d0]] == [drop(r) for r in bl[s["seed"]][:d0]]))
            print(f"  журнал до первого события совпадает с базой того же сида бит в бит: {sum(x for _, x in same)} из {len(same)}")
            res["pre_same"] = same
    if jout: json.dump(res, open(jout, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
