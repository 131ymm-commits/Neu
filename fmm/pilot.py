"""FMM-01, пилот на раннере (план и критерии — experiments/2026-12-15_FMM-01/README.md, §5). Пилот — не тест: его сиды
в попытку не входят. Каждая выданная схема проверяется fmm/verify.py (правда — fmm/scheme.py, два способа); схема, не прошедшая
правду, — провал части (критерий «правда» в сводке).
python3 fmm/pilot.py ЧАСТЬ OUT [--workers 4] [--formats 222,223] [--seconds S] [--km ПАПКА_КОДА_KM] [--dry]
  --dry — сухой прогон цепочки (малые параметры: 4 сида, короткие пути; критерий не оценивается), для сессии и заглушек;
  p1  — одно блуждание 3×3×3 от школьной схемы: шаг KM (walk 1) и равномерный (walk 0), сиды 1001–1100, до 10⁷ итераций,
        остановка на 23; критерий — у шага KM не меньше 90 из 100 путей дошли до 23 (KM, 2212.01175: > 95 % путей длины 10⁷);
  p2  — алгоритм 2 KM (fmm/pool.c), ℓ = 10⁶, s = 200, сид 2001 + номер формата в FORMATS; формат с известным рангом
        из MUST — цель этот ранг, предел --seconds (критерий: достигнут); остальные — без цели, до предела (описательно);
  p3a — плюс-переходы (Arai, 2312.16960, рис. 1): 4×4×4, walk 0, T = 10⁸, L = 5·10³ и L = 0, сиды 3001–3010;
        критерий — медиана наименьшего ранга при T = 10⁸ с плюс-переходами ниже, чем без них;
  p3b — код KM 2023 (updated_code, коммит e31a0a0f…; наша обвязка: вызов за вызовом, каждый — split, затем путь до L flip
        без сведения) против fmm/flip.c (walk 0, тот же L) при равном времени --seconds; формат — --formats (один);
        2 прогона каждого кода параллельно, затем ещё 2 (сиды 3101–3104 у нас, 3201–3204 у KM); описательно;
  p4  — скорость: итераций в секунду по форматам и видам шага за --seconds; описательно.
Вывод: OUT/<часть>/ — сырой вывод прогонов; OUT/<часть>.json — записи прогонов, сводка и критерий."""
import argparse, concurrent.futures as cf, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify as V, km_import as K, scheme as S  # noqa: E402

FORMATS = ["222", "223", "224", "233", "225", "234", "333",               # MUST: n·m·p ≤ 27
           "235", "244", "334", "245", "335", "255", "344", "345", "355", "444", "445", "455", "555"]
MUST = {"222": 7, "223": 11, "224": 14, "233": 15, "225": 18, "234": 20, "333": 23}  # KM, 2212.01175, табл. 1 и папка solutions
KM_FROM_STANDARD = {"235": 25, "244": 26, "334": 29, "245": 33, "335": 36, "255": 40, "344": 38, "345": 47, "355": 58,
                    "444": 47, "445": 60, "455": 76, "555": 97}  # имена файлов solutions KM (455 — над Z, 555 — от школьной)


def build(tmp):
    exe = {}
    for prog in ("flip", "pool"):
        exe[prog] = os.path.join(tmp, prog)
        subprocess.run(["gcc", "-O2", "-o", exe[prog], os.path.join(HERE, prog + ".c")], check=True)
    return exe


def run1(cmd, outpath, timeout):
    t0 = time.time()
    with open(outpath, "w") as fo:
        try:
            r = subprocess.run([str(c) for c in cmd], stdout=fo, stderr=subprocess.PIPE, text=True, timeout=timeout)
            rc, err = r.returncode, r.stderr[-400:]
        except subprocess.TimeoutExpired:
            rc, err = -9, "таймаут"
    return {"rc": rc, "wall": round(time.time() - t0, 3), "stderr": err}


def check_out(path, fmt):
    n, m, p = map(int, fmt)
    try:
        rep = V.report(path, n, m, p)
    except Exception as e:  # noqa: BLE001 — неразборный вывод — провал правды
        return {"ok": False, "error": repr(e)[:300]}
    S_ = rep["summary"]
    return {"ok": rep["ok"], "best": rep["best"]["rank"], "best_irreducible": rep["best"]["irreducible"],
            "current": rep["current"]["rank"], "summary": S_, "traj": [(r, f) for r, f, _ in rep["trajectory"]],
            "flips_per_s": round(S_["flips"] / S_["sec"], 1) if S_["sec"] > 0 else None}


def par(tasks, workers):
    """tasks: [(ключ, команда, файл вывода, таймаут)] → {ключ: результат run1}."""
    out = {}
    with cf.ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(run1, c, o, t): k for k, c, o, t in tasks}
        for f in cf.as_completed(futs): out[futs[f]] = f.result()
    return out


DRY = False


def p1(exe, out, workers):
    tasks, meta = [], {}
    seeds, steps = (range(91001, 91005), 2 * 10**5) if DRY else (range(1001, 1101), 10**7)  # сухой прогон — сиды вне пилота (р2 проверяющего, находка 3)
    for kind in (1, 0):
        for seed in seeds:
            k = f"w{kind}_s{seed}"; o = os.path.join(out, k + ".txt")
            tasks.append((k, [exe["flip"], 3, 3, 3, seed, steps, 0, kind, 23, 0], o, 1800)); meta[k] = (kind, seed, o)
    res = par(tasks, workers); runs = []
    for k, (kind, seed, o) in sorted(meta.items()):
        rec = {"key": k, "walk": kind, "seed": seed, **res[k], **check_out(o, "333")}
        rec["iters_to_23"] = next((f for r, f in rec.get("traj", []) if r == 23), None)
        runs.append(rec)
    by = {kind: [r for r in runs if r["walk"] == kind] for kind in (1, 0)}
    summ = {f"walk{kind}": {"runs": len(v), "reached_23": sum(1 for r in v if r.get("ok") and r.get("best") == 23),
                            "reached_24_or_less": sum(1 for r in v if r.get("ok") and r.get("best", 99) <= 24),
                            "iters_to_23_sorted": sorted(r["iters_to_23"] for r in v if r["iters_to_23"] is not None)} for kind, v in by.items()}
    truth = all(r.get("ok") and r["rc"] == 0 for r in runs)
    crit = {"rule": "шаг KM (walk 1): не меньше 90 из 100 путей дошли до 23 за 10⁷ итераций; все схемы прошли правду",
            "reached_23_walk1": summ["walk1"]["reached_23"], "truth": truth, "passed": None if DRY else (truth and summ["walk1"]["reached_23"] >= 90)}
    return {"runs": runs, "summary": summ, "criterion": crit}


def p2(exe, out, workers, formats, seconds):
    tasks, meta = [], {}
    for fmt in formats:
        idx = FORMATS.index(fmt); seed = (92001 if DRY else 2001) + idx; tgt = MUST.get(fmt, 0); n, m, p = fmt  # сухой прогон — сиды вне пилота
        k = f"f{fmt}_s{seed}"; o = os.path.join(out, k + ".txt")
        ell, s_ = (10**4, 4) if DRY else (10**6, 200)
        tasks.append((k, [exe["pool"], n, m, p, seed, ell, s_, tgt, seconds], o, seconds + 600)); meta[k] = (fmt, seed, tgt, o)
    res = par(tasks, workers); runs = []
    for k, (fmt, seed, tgt, o) in sorted(meta.items()):
        rec = {"key": k, "format": fmt, "seed": seed, "target": tgt, "km_from_standard": KM_FROM_STANDARD.get(fmt), **res[k], **check_out(o, fmt)}
        runs.append(rec)
    must = [r for r in runs if r["format"] in MUST]
    truth = all(r.get("ok") and r["rc"] == 0 for r in runs)
    crit = {"rule": "форматы с n·m·p ≤ 27: достигнут известный ранг (MUST) в пределах времени; все схемы прошли правду",
            "must": {r["format"]: (r.get("best"), MUST[r["format"]]) for r in must}, "truth": truth,
            "passed": None if DRY else (truth and all(r.get("best") == MUST[r["format"]] for r in must) if must else None)}
    return {"runs": runs, "criterion": crit}


def min_rank_at(traj, T):
    best = None
    for r, f in traj:
        if f <= T: best = r
    return best


def p3a(exe, out, workers):
    tasks, meta = [], {}
    seeds, T, Lp = (range(93001, 93003), 2 * 10**5, 500) if DRY else (range(3001, 3011), 10**8, 5000)  # сухой прогон — сиды вне пилота
    for L in (Lp, 0):
        for seed in seeds:
            k = f"L{L}_s{seed}"; o = os.path.join(out, k + ".txt")
            tasks.append((k, [exe["flip"], 4, 4, 4, seed, T, L, 0, 0, 0], o, 3600)); meta[k] = (L, seed, o)
    res = par(tasks, workers); runs = []
    for k, (L, seed, o) in sorted(meta.items()):
        rec = {"key": k, "L": L, "seed": seed, **res[k], **check_out(o, "444")}
        rec["min_rank_at"] = {str(T): min_rank_at(rec.get("traj", []), T) for T in (10**4, 10**5, 10**6, 10**7, 10**8)}
        runs.append(rec)

    def med(v): v = sorted(v); return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2 if v else None
    with_, without = [r["best"] for r in runs if r["L"] > 0 and r.get("ok")], [r["best"] for r in runs if r["L"] == 0 and r.get("ok")]
    truth = all(r.get("ok") and r["rc"] == 0 for r in runs)
    crit = {"rule": "медиана наименьшего ранга при T = 10⁸: с плюс-переходами (L = 5·10³) ниже, чем без них (L = 0); все схемы прошли правду",
            "median_plus": med(with_), "median_noplus": med(without), "truth": truth,
            "passed": None if DRY else (truth and len(with_) == 10 and len(without) == 10 and med(with_) < med(without))}
    return {"runs": runs, "criterion": crit}


def km_loop(kmbin, fmt, seconds, L, seed0, work, keep):
    """Обвязка кода KM 2023: старт — школьная схема в их записи; вызов за вызовом (split = 1, restart = 1, split_distance 10,
    без их проверки), пока не вышло время; каждый вызов — новый сид seed0·10⁶ + k (было seed0·1000 + k: сиды разных прогонов
    совпадали после 1000 вызовов — р2 проверяющего, находка 6). Окружение — пустое (env -i). Рабочая папка
    work — временная, вне OUT (каждый вызов пишет новый файл схемы); в OUT копируется только лучшая схема (keep)."""
    n, m, p = map(int, fmt)
    os.makedirs(work, exist_ok=True)
    cur = os.path.join(work, "start.exp")
    with open(cur, "w") as f:
        for i in range(n):
            for j in range(m):
                for k in range(p): f.write(f"(a{i+1}{j+1})*(b{j+1}{k+1})*(c{k+1}{i+1})\n")
    t0 = time.time(); traj = []; calls = 0; best = n * m * p; best_file = cur; err = ""
    while time.time() - t0 < seconds:
        r = subprocess.run(["env", "-i", "PATH=/usr/bin:/bin", kmbin, os.path.basename(cur), str(n), str(m), str(p), str(L), "1", "1", "10", "0",
                            str(seed0 * 10**6 + calls)], cwd=work, capture_output=True, text=True, timeout=max(60, seconds + 120))
        calls += 1
        lines = [x for x in r.stdout.strip().split("\n") if "," in x]
        if r.returncode != 0 or not lines: err = (r.stderr or r.stdout)[-300:]; break
        name, rank = lines[-1].rsplit(",", 1); prev = cur; cur = os.path.join(work, name.strip()); rank = int(rank)
        if rank < best: best, best_file = rank, cur; traj.append((rank, round(time.time() - t0, 3), calls))
        if prev not in (best_file, cur) and os.path.basename(prev) != "start.exp": os.remove(prev)
    try:  # правка р2 проверяющего, находка 1: неразборный вывод KM — провал правды этого прогона, а не падение всей части без json
        allt = K.load_exp(best_file, n, m, p)
    except Exception as e:  # noqa: BLE001
        allt, err = [], (err + " | разбор: " + repr(e))[-300:]
    terms = [t for t in allt if all(t)]  # нулевые строки KM (их ранг их считает) — не слагаемые
    ok = bool(allt) and S.check_z2(terms, n, m, p) and S.check_z2_random(terms, n, m, p) and len(allt) == best
    shutil.copy(best_file, keep)
    return {"code": "KM2023", "seed": seed0, "calls": calls, "wall": round(time.time() - t0, 3), "best": len(terms) if ok else best,
            "best_reported": best, "zero_rows": len(allt) - len(terms), "ok": ok,
            "best_irreducible": V.irreducible(terms), "traj_rank_sec_calls": traj, "error": err}


def p3b(exe, out, workers, fmt, seconds, kmdir):
    n, m, p = map(int, fmt); L = 10**4 if DRY else 10**6
    ktmp = tempfile.mkdtemp(prefix="fmm_km_"); kmbin = os.path.join(ktmp, "flip_km2023")  # не в OUT: туда идёт только вывод
    src = [os.path.join(kmdir, x) for x in ("main_mm.cpp", "tensor.cpp", "mm.cpp", "pairSet.cpp")]
    if os.path.isfile(os.path.join(kmdir, "stub_km.py")):  # заглушка для сухого прогона: код KM в сессии не запускается
        kmbin = os.path.join(kmdir, "stub_km.py")
    else:
        cxx = shutil.which("clang++") or shutil.which("g++")
        subprocess.run([cxx, *src, "-O3", "-o", kmbin], check=True)
    runs = []
    for rnd in range(2):
        with cf.ThreadPoolExecutor(4) as ex:
            futs = []
            for q in range(2):
                seed_ours = (93101 if DRY else 3101) + 2 * rnd + q; seed_km = (93201 if DRY else 3201) + 2 * rnd + q  # сухой прогон — вне пилота
                o = os.path.join(out, f"ours_s{seed_ours}.txt")
                futs.append(("ours", seed_ours, o, ex.submit(run1, [exe["flip"], n, m, p, seed_ours, 10**15, L, 0, 0, seconds], o, seconds + 600)))
                futs.append(("km", seed_km, None, ex.submit(km_loop, kmbin, fmt, seconds, L, seed_km, os.path.join(ktmp, f"km_s{seed_km}"),
                                                            os.path.join(out, f"km_s{seed_km}_best.exp"))))
            for code, seed, o, f in futs:
                r = f.result()
                if code == "ours": runs.append({"code": "ours", "seed": seed, **r, **check_out(o, fmt)})
                else: runs.append(r)
    truth = all(r.get("ok") for r in runs)
    return {"format": fmt, "seconds": seconds, "L": L, "runs": runs,
            "summary": {c: sorted(r.get("best") for r in runs if r.get("code") == c) for c in ("ours", "KM2023")},
            "criterion": {"rule": "описательно; все схемы обоих кодов прошли нашу правду", "truth": truth, "passed": truth}}


def p4(exe, out, workers, seconds):
    tasks, meta = [], {}
    for fmt in ("333", "444", "455", "555", "666"):
        n, m, p = fmt
        for kind in (0, 1):
            k = f"f{fmt}_w{kind}"; o = os.path.join(out, k + ".txt")
            tasks.append((k, [exe["flip"], n, m, p, 94001 if DRY else 4001, 10**15, 0, kind, 0, seconds], o, seconds + 600)); meta[k] = (fmt, kind, o)
    res = par(tasks, workers); runs = []
    for k, (fmt, kind, o) in sorted(meta.items()):
        runs.append({"key": k, "format": fmt, "walk": kind, **res[k], **check_out(o, fmt)})
    truth = all(r.get("ok") and r["rc"] == 0 for r in runs)
    return {"runs": runs, "criterion": {"rule": "описательно; все схемы прошли правду", "truth": truth, "passed": truth}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["p1", "p2", "p3a", "p3b", "p4"]); ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--formats", default="")
    ap.add_argument("--seconds", type=float, default=900); ap.add_argument("--km", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(); DRY = a.dry
    od = os.path.join(a.out, a.part); os.makedirs(od, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="fmm_"); exe = build(tmp); t0 = time.time()
    if a.part == "p1": res = p1(exe, od, a.workers)
    elif a.part == "p2": res = p2(exe, od, a.workers, [f for f in a.formats.split(",") if f], a.seconds)
    elif a.part == "p3a": res = p3a(exe, od, a.workers)
    elif a.part == "p3b": res = p3b(exe, od, a.workers, a.formats, a.seconds, a.km)
    else: res = p4(exe, od, a.workers, a.seconds)
    res["part"] = a.part; res["wall_total"] = round(time.time() - t0, 1)
    c = res["criterion"]; res["dry"] = DRY
    json.dump(res, open(os.path.join(a.out, a.part + ".json"), "w"), ensure_ascii=False, indent=1)
    # ERRORS № 442 (р3 проверяющего): «нет вердикта» бывает по двум причинам — сухой прогон или часть без цели; надпись — по причине
    label = {True: "прошёл", False: "НЕ прошёл", None: "не оценивается (сухой прогон)" if DRY else "описательно, цели нет"}[c["passed"]]
    print(a.part, "критерий:", c["rule"], "→", label, "| правда:", "цела" if c["truth"] else "ПРОВАЛЕНА (выход 1)")
    sys.exit(0 if c["truth"] else 1)
