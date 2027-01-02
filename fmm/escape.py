"""FMM-01, П5 — пилот механизма выхода из изолированных схем 4×4×4 (замысел — experiments/2026-12-15_FMM-01/README.md,
§5, «П5»). Пилот — не тест: сиды 5001–5040 в попытку не входят; цели нет, всё описательно.
Общее: Z2, 4×4×4, старт — школьная схема, fmm/flip.c (код не меняется), walk 0, плюс-флаг L = 5·10³, бюджет прогона —
10⁹ итераций flip.c (поле «итерации» строки S; итерации, а не flip — р3, № 6).
  A — одно блуждание 10⁹ кусками по 10⁷ с продолжением от текущей (р4, № 2: «C без перезапуска», контрольные точки);
  B — 10 блужданий по 10⁸ от школьной схемы (каждое — куски по 10⁷ с продолжением), лучшая из 10;
  C — куски по 10⁷: если у текущей схемы в конце куска 0 пар слагаемых с общим множителем (схема изолирована) — новый
      старт от школьной, иначе продолжение от текущей;
  D — 10 лестниц рёберных ограничений (Arai, Ichikawa, Hukushima, 2312.16960, Alg. 4 и §6.3); своё чтение, названо в README:
      фаза (n′, m′, p′) — вызов flip.c на этом формате, init — слагаемые, у которых все три множителя внутри подформата,
      в его раскладке; после фазы — вложение обратно, внешние слагаемые не трогаются; фазы (2,2,2) → … → (4,4,4) по Alg. 4
      (на шаг +1 к наименьшему измерению ниже предела, при равенстве — к первому); границы фаз t_i = round(T^(i/k))
      равные T_i (р4, № 3: прежнее «по логарифму» отдавало полной фазе 92,8 %), T пропущенной фазы переходит к следующей (р4, № 4);
      в следующую фазу — текущая схема, в следующую лестницу — лучшая полная схема прошлой лестницы, при ничьей — последняя
      найденная (р4, № 5; своё чтение Arai §6.3);
  E — контроль D′ (р4, № 3б): те же 10 лестниц без подфаз — только полная фаза 10⁸ (куски по 10⁷ с продолжением) от того же
      старта, что у D. Отделяет лестницу от перезапуска от лучшей.
Меры (р4, № 1, 2): первое ≤ 48 — вызов, итерации и flip до вызова, flip и секунды внутри вызова, итерации по доле вызова;
изолированность — доля контрольных точек (конец каждого вызова: у A, B, C, E — каждые 10⁷ итераций, у D — конец фазы,
≈ 1,43·10⁷) с текущей полной схемой без пар.
Правда: каждая полная схема — лучшая и текущая после каждого вызова (у D — после вложения) — verify.check (два способа,
биты в формате, ненулевые множители). Провал правды — провал ветви, выход 1.
python3 fmm/escape.py ВЕТВЬ OUT [--workers 4] [--dry]; flip.c сверяется с замком f5a74aa8 по sha256 (р4, № 8).
  --dry — сухой прогон цепочки: сиды +90 000, 2 сида, малый бюджет.
Вывод: OUT/p5_<ветвь>/ — сырой вывод вызовов; OUT/p5_<ветвь>.json — записи прогонов и сводка."""
import argparse, concurrent.futures as cf, hashlib, json, math, os, statistics, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify as V, scheme as S  # noqa: E402

FULL = (4, 4, 4)
L_PLUS = 5000
SEEDS = {"A": range(5001, 5011), "B": range(5011, 5021), "C": range(5021, 5031), "D": range(5031, 5041), "E": range(5041, 5051)}
FLIP_SHA = "cbe3b353b457664f9cca07bdcb013aafa2e4a1c958f5394487316b3d93c85011"  # fmm/flip.c на коммите замка f5a74aa8
DRY_SHIFT = 90000
REAL = {"budget": 10**9, "walks": 10, "chunk": 10**7, "ladders": 10}
DRYP = {"budget": 2 * 10**5, "walks": 4, "chunk": 2 * 10**4, "ladders": 2}


def lay(n, m, p):
    """Строки и столбцы множителей: a — n×m (бит i·m+j), b — m×p (j·p+k), c — n×p (i·p+k)."""
    return ((n, m), (m, p), (n, p))


def recode(t, frm, to):
    """Слагаемое из раскладки формата frm в раскладку формата to; бит вне to — ValueError."""
    out = []
    for q, ((_, c1), (r2, c2)) in enumerate(zip(lay(*frm), lay(*to))):
        x, y = t[q], 0
        while x:
            b = x & -x; x ^= b
            r, c = divmod(b.bit_length() - 1, c1)
            if r >= r2 or c >= c2: raise ValueError("бит вне формата")
            y |= 1 << (r * c2 + c)
        out.append(y)
    return tuple(out)


def inside(t, sub, full=FULL):
    try:
        recode(t, full, sub)
        return True
    except ValueError:
        return False


def split(terms, sub, full=FULL):
    """→ (внутренние слагаемые в раскладке sub, внешние в раскладке full)."""
    ins = [t for t in terms if inside(t, sub, full)]
    outs = [t for t in terms if not inside(t, sub, full)]
    return [recode(t, full, sub) for t in ins], outs


def embed(sub_terms, sub, full=FULL):
    return [recode(t, sub, full) for t in sub_terms]


def npairs(terms):
    """Пары слагаемых с общим множителем (по каждой из трёх позиций): 0 — схема изолирована, flip невозможен."""
    n = 0
    for q in range(3):
        cnt = {}
        for t in terms: cnt[t[q]] = cnt.get(t[q], 0) + 1
        n += sum(v * (v - 1) // 2 for v in cnt.values())
    return n


def ladder_formats(n, m, p):
    """Arai, Alg. 4: от (2,2,2), за фазу +1 к наименьшему измерению ниже предела (при равенстве — к первому); фаз n+m+p−5."""
    cur, lim, out = [2, 2, 2], [n, m, p], [(2, 2, 2)]
    while cur != lim:
        i = min((i for i in range(3) if cur[i] < lim[i]), key=lambda i: (cur[i], i))
        cur[i] += 1; out.append(tuple(cur))
    assert len(out) == n + m + p - 5
    return out


def splits(total, k):
    """Итерации фаз: равные T_i = total // k, остаток — последней фазе (р4, № 3а; прежние границы round(total^(i/k)) отдавали полной фазе 92,8 %)."""
    T = [total // k] * (k - 1) + [total - (total // k) * (k - 1)]
    assert sum(T) == total and all(x > 0 for x in T), T
    return T


def truth(terms, seed=0):
    c = V.check(terms, *FULL, seed=seed)
    return bool(c["tensor"] and c["algorithm"] and c["in_format"] and c["nonzero"])


def run_flip(exe, fmt, seed, steps, init, path, timeout=3600):
    """Один вызов flip.c (walk 0, L = 5·10³, без цели и предела времени); init — слагаемые в раскладке fmt или None (школьная)."""
    cmd = [exe, *map(str, fmt), str(seed), str(steps), str(L_PLUS), "0", "0", "0"]
    if init is not None:
        with open(path + ".init", "w") as f:
            f.write(f"{len(init)}\n" + "".join(f"{a:x} {b:x} {c:x}\n" for a, b, c in init))
        cmd.append(path + ".init")
    t0 = time.time()
    with open(path, "w") as fo:
        r = subprocess.run(cmd, stdout=fo, stderr=subprocess.PIPE, text=True, timeout=timeout)
    if r.returncode != 0: raise RuntimeError(f"flip.c, код {r.returncode}: {r.stderr[-300:]}")
    traj, summ, best, cur = V.parse(open(path).read())
    if summ["tries"] != steps: raise RuntimeError(f"итераций {summ['tries']} при steps {steps}")
    return {"traj": traj, "summ": summ, "best": best, "cur": cur, "wall": time.time() - t0}


class Run:
    """Учёт прогона: лучшая полная схема, правда, итерации, первое достижение ≤ 48 (вызов, итерации до вызова, секунды)."""
    def __init__(self, branch, seed):
        self.r = {"branch": branch, "seed": seed, "calls": [], "iters": 0, "flips": 0, "wall": 0.0, "truth": True, "first48": None,
                  "restarts": 0, "skipped_phases": 0, "carried_iters": 0, "ladders": []}
        self.best = None; self.full = []; self.cur_last = None

    def call(self, res, outs, fmt, tseed):
        """res — вывод flip.c на формате fmt; outs — внешние слагаемые (полная раскладка), их число — добавка к рангу."""
        best_full = outs + embed(res["best"], fmt)
        cur_full = outs + embed(res["cur"], fmt)
        ok = truth(best_full, tseed) and truth(cur_full, tseed + 1)
        k = len(self.r["calls"])
        if self.r["first48"] is None:  # р4, № 1: ход внутри вызова — по трассе flip.c (ранг, flip, секунды)
            hit = [(fl, sec) for rk, fl, sec in res["traj"] if len(outs) + rk <= 48]
            if hit:
                tries, flips = res["summ"]["tries"], res["summ"]["flips"]
                self.r["first48"] = {"call": k, "iters_before": self.r["iters"], "flips_before": self.r["flips"], "flips_in_call": hit[0][0],
                                     "sec_in_call": hit[0][1], "iters_est": self.r["iters"] + (round(tries * hit[0][0] / flips) if flips > 0 else 0)}
        self.r["calls"].append({"fmt": "".join(map(str, fmt)), "iters": res["summ"]["tries"], "best": len(best_full),
                                "cur": len(cur_full), "cur_pairs": npairs(cur_full), "plus": res["summ"]["plus"],
                                "wall": round(res["wall"], 3), "truth": ok})
        self.r["iters"] += res["summ"]["tries"]; self.r["flips"] += res["summ"]["flips"]; self.r["wall"] += res["wall"]; self.r["truth"] &= ok
        if self.best is None or len(best_full) < len(self.best): self.best = best_full
        self.full.append((best_full, cur_full)); self.cur_last = cur_full
        return cur_full

    def done(self, last_cur):
        self.r["best"] = len(self.best)
        self.r["best_pairs"] = npairs(self.best)
        self.r["end_pairs"] = npairs(last_cur)
        self.r["end_isolated"] = self.r["end_pairs"] == 0
        cp = [c["cur_pairs"] == 0 for c in self.r["calls"]]  # контрольные точки — концы вызовов (р4, № 2)
        self.r["frac_iso_checkpoints"] = sum(cp) / len(cp) if cp else None
        self.r["best_scheme"] = [[f"{x:x}" for x in t] for t in self.best]
        self.r["wall"] = round(self.r["wall"], 3)
        return self.r


def walk(R, exe, s, total, chunk, start, k0, work, tag, runner):
    """Блуждание total итераций кусками по chunk с продолжением от текущей; start — схема или None (школьная). Возвращает текущую и k."""
    cur, used, k = start, 0, k0
    while used < total:
        steps = min(chunk, total - used)
        cur = R.call(runner(exe, FULL, s * 10**4 + k, steps, cur, os.path.join(work, f"{tag}_{s}_{k}.txt")), [], FULL, s + k)
        used += steps; k += 1
    return cur, k


def run_A(exe, s, P, work, runner=run_flip):
    R = Run("A", s)
    cur, _ = walk(R, exe, s, P["budget"], P["chunk"], None, 0, work, "A", runner)
    return R.done(cur)


def run_B(exe, s, P, work, runner=run_flip):
    R = Run("B", s); per = P["budget"] // P["walks"]; iso = 0; k = 0
    for _ in range(P["walks"]):
        cur, k = walk(R, exe, s, per, P["chunk"], None, k, work, "B", runner)
        iso += npairs(cur) == 0
    R.r["isolated_walks"] = iso
    return R.done(cur)


def run_C(exe, s, P, work, runner=run_flip):
    R = Run("C", s); cur, used, k = None, 0, 0
    while used < P["budget"]:
        steps = min(P["chunk"], P["budget"] - used)
        cur = R.call(runner(exe, FULL, s * 10**4 + k, steps, cur, os.path.join(work, f"C_{s}_{k}.txt")), [], FULL, s + k)
        used += steps; k += 1
        if npairs(cur) == 0 and used < P["budget"]:
            R.r["restarts"] += 1; cur = None  # новый старт от школьной схемы
    return R.done(cur if cur is not None else S.standard(*FULL))


def ladder_best(R, n0):
    """Лучшая полная схема среди вызовов лестницы (с вызова n0): лучшая и текущая каждого вызова; при ничьей — последняя найденная (р4, № 5)."""
    out = None
    for c in R.full[n0:]:
        for t in c:
            if out is None or len(t) <= len(out): out = t
    return out


def run_D(exe, s, P, work, runner=run_flip):
    R = Run("D", s); phases = ladder_formats(*FULL); per = P["budget"] // P["ladders"]; Ts = splits(per, len(phases)); k = 0
    cur = S.standard(*FULL)
    for lad in range(P["ladders"]):
        n0 = len(R.full); carry = 0; R.r["ladders"].append({"start": len(cur)})
        for sub, T in zip(phases, Ts):
            ins, outs = split(cur, sub)
            if not ins:  # р4, № 4: итерации пропущенной фазы переходят к следующей
                R.r["skipped_phases"] += 1; carry += T; continue
            res = runner(exe, sub, s * 10**4 + k, T + carry, ins, os.path.join(work, f"D_{s}_{lad}_{''.join(map(str, sub))}.txt"))
            R.r["carried_iters"] += carry; carry = 0
            cur = R.call(res, outs, sub, s + k); k += 1
        assert carry == 0, "итерации пропущенной полной фазы потеряны"
        lb = ladder_best(R, n0); R.r["ladders"][-1]["best"] = len(lb); cur = list(lb)  # следующая лестница — от лучшей этой
    return R.done(R.cur_last)


def run_E(exe, s, P, work, runner=run_flip):
    """Контроль D′ (р4, № 3б): 10 лестниц без подфаз — только полная фаза (куски по chunk), старт — по правилу D."""
    R = Run("E", s); per = P["budget"] // P["ladders"]; k = 0; cur = S.standard(*FULL)
    for _ in range(P["ladders"]):
        n0 = len(R.full); R.r["ladders"].append({"start": len(cur)})
        _, k = walk(R, exe, s, per, P["chunk"], list(cur), k, work, "E", runner)
        lb = ladder_best(R, n0); R.r["ladders"][-1]["best"] = len(lb); cur = list(lb)
    return R.done(R.cur_last)


RUNNERS = {"A": run_A, "B": run_B, "C": run_C, "D": run_D, "E": run_E}


def cens_median(xs):
    """Медиана с цензурой (р4, № 1): не дошедшие — +∞ («> бюджета»); если дошли не больше половины — None."""
    v = sorted(math.inf if x is None else x for x in xs); m = statistics.median(v) if v else math.inf
    return None if math.isinf(m) else m


def summary(recs):
    best = [r["best"] for r in recs]
    f48 = [r["first48"] for r in recs]
    iso = [r["frac_iso_checkpoints"] for r in recs if r["frac_iso_checkpoints"] is not None]   # None — прогон без вызовов
    return {"runs": len(recs), "frac_le48": sum(b <= 48 for b in best) / len(best), "frac_le47": sum(b <= 47 for b in best) / len(best),
            "median_best": statistics.median(best), "best_min": min(best), "frac_end_isolated": sum(r["end_isolated"] for r in recs) / len(recs),
            "frac_best_isolated": sum(r["best_pairs"] == 0 for r in recs) / len(recs),
            "mean_frac_iso_checkpoints": (statistics.mean(iso) if iso else None),
            "reached48": sum(f is not None for f in f48), "frac_reached48": sum(f is not None for f in f48) / len(recs),
            "median_iters_to_48_cens": cens_median([f["iters_est"] if f else None for f in f48]),
            "median_flips_to_48_cens": cens_median([f["flips_before"] + f["flips_in_call"] if f else None for f in f48]),
            "iters_total": [r["iters"] for r in recs], "truth": all(r["truth"] for r in recs)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("branch", choices=sorted(RUNNERS)); ap.add_argument("out")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    P = DRYP if a.dry else REAL
    seeds = [s + DRY_SHIFT for s in SEEDS[a.branch]][:2] if a.dry else list(SEEDS[a.branch])
    work = os.path.join(a.out, "p5_" + a.branch); os.makedirs(work, exist_ok=True)
    sha = hashlib.sha256(open(os.path.join(HERE, "flip.c"), "rb").read()).hexdigest()
    if sha != FLIP_SHA: print(f"flip.c не совпадает с замком f5a74aa8: {sha}"); sys.exit(1)
    tmp = tempfile.mkdtemp(); exe = os.path.join(tmp, "flip")
    subprocess.run(["gcc", "-O2", "-o", exe, os.path.join(HERE, "flip.c")], check=True)
    t0 = time.time(); recs = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(RUNNERS[a.branch], exe, s, P, work): s for s in seeds}
        for f in cf.as_completed(futs):
            s = futs[f]
            try:
                recs.append(f.result())
            except Exception as e:  # noqa: BLE001 — сбой прогона — провал правды ветви
                recs.append({"branch": a.branch, "seed": s, "error": repr(e)[:400], "truth": False})
    recs.sort(key=lambda r: r["seed"])
    good = [r for r in recs if "error" not in r]
    summ = summary(good) if good else {"runs": 0, "truth": False}
    summ["truth"] = summ["truth"] and len(good) == len(recs)
    doc = {"part": "p5_" + a.branch, "dry": a.dry, "params": P, "L": L_PLUS, "seeds": seeds, "flip_sha256": sha, "records": recs, "summary": summ,
           "wall": round(time.time() - t0, 1)}
    json.dump(doc, open(os.path.join(a.out, f"p5_{a.branch}.json"), "w"), ensure_ascii=False, indent=1)
    label = "не оценивается (сухой прогон)" if a.dry else "описательно, цели нет"
    print(f"p5_{a.branch} критерий: нет → {label} | правда:", "цела" if summ["truth"] else "ПРОВАЛЕНА (выход 1)")
    sys.exit(0 if summ["truth"] else 1)


if __name__ == "__main__":
    main()
