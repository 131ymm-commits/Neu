"""FMM-01, попытка: обвязка над fmm/escape.py — те же ветви A–E, бюджет 10⁹ итераций, L = 5·10³, старт и правда, что в П5.

Слова автора: «хм умножение больших матриц. давай пробовать». План — README, §6 «Попытка: план»; регистрация — PREREG-FMM-01.md.
Новое здесь — только сиды попытки и деление ветви на части. Код ветвей не трогается: fmm/ — как в коммите 66b19541
(проверяет задание), flip.c — sha256 замка f5a74aa8 (проверяет и эта обвязка, и escape.py).
Запуск: python3 attempt.py ВЕТВЬ ЧАСТЬ ЧАСТЕЙ OUT [--workers 4] [--dry] → OUT/att_<ветвь>_<часть>.json.
"""
import argparse, concurrent.futures as cf, hashlib, json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
FMM = os.path.normpath(os.path.join(HERE, "..", "..", "fmm"))
sys.path.insert(0, FMM)
import escape as X  # noqa: E402

N_ARM = 120  # прогонов на ветвь — по заданию fmm_att_power (gha_out/fmm_att_power/power.txt): мощность 0,807 при 0,05 → 0,20 и α 0,005
BASE = {"A": 6001, "B": 7001, "C": 8001, "D": 9001, "E": 10001}
DRY_SHIFT = 90000
PILOT = set(range(5001, 5051))
CALLS_MAX = 10**4  # сиды вызовов — s·10⁴ + k (escape.py), k < 10⁴


def seeds_all(branch, n=None):
    n = N_ARM if n is None else n
    return [BASE[branch] + i for i in range(n)]


def seeds_of(branch, part, parts, n=None, dry=False):
    """Часть part из parts — сплошной кусок сидов ветви; в сухом прогоне — первые два его сида + DRY_SHIFT."""
    if not 0 <= part < parts:
        raise ValueError("часть вне 0..parts-1")
    v = seeds_all(branch, n)
    s = v[part * len(v) // parts:(part + 1) * len(v) // parts]
    return [x + DRY_SHIFT for x in s][:2] if dry else s


def check_disjoint(n=None, P=X.REAL):
    """Сиды прогонов попытки и их сухого прогона не пересекаются между собой и с пилотом П5 (и его сухим прогоном);
    вызовов на прогон меньше 10⁴, так что сиды вызовов s·10⁴ + k разных прогонов тоже не пересекаются."""
    n = N_ARM if n is None else n
    calls = max(P["budget"] // P["chunk"], P["ladders"] * 7)  # A, B, C, E — куски; D — 7 фаз на лестницу
    if calls >= CALLS_MAX:
        raise ValueError(f"вызовов на прогон {calls} ≥ {CALLS_MAX}: сиды вызовов пересекутся")
    att = [s for b in sorted(BASE) for s in seeds_all(b, n)]
    dry = [s + DRY_SHIFT for s in att]
    used = PILOT | {s + 90000 for s in PILOT}
    every = att + dry
    if len(set(every)) != len(every) or used & set(every):
        raise ValueError("сиды попытки пересекаются между собой или с пилотом П5")
    return len(att)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("branch", choices=sorted(X.RUNNERS)); ap.add_argument("part", type=int); ap.add_argument("parts", type=int)
    ap.add_argument("out"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    if N_ARM is None:
        print("N_ARM не задан — задание остановлено"); sys.exit(1)
    check_disjoint()
    P = X.DRYP if a.dry else X.REAL
    seeds = seeds_of(a.branch, a.part, a.parts, dry=a.dry)
    name = f"att_{a.branch}_{a.part}"
    work = os.path.join(a.out, name); os.makedirs(work, exist_ok=True)
    sha = hashlib.sha256(open(os.path.join(FMM, "flip.c"), "rb").read()).hexdigest()
    if sha != X.FLIP_SHA:
        print(f"flip.c не совпадает с замком f5a74aa8: {sha}"); sys.exit(1)
    tmp = tempfile.mkdtemp(); exe = os.path.join(tmp, "flip")
    subprocess.run(["gcc", "-O2", "-o", exe, os.path.join(FMM, "flip.c")], check=True)
    t0 = time.time(); recs = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(X.RUNNERS[a.branch], exe, s, P, work): s for s in seeds}
        for f in cf.as_completed(futs):
            s = futs[f]
            try:
                recs.append(f.result())
            except Exception as e:  # noqa: BLE001 — сбой прогона — провал правды части
                recs.append({"branch": a.branch, "seed": s, "error": repr(e)[:400], "truth": False})
    recs.sort(key=lambda r: r["seed"])
    good = [r for r in recs if "error" not in r]
    summ = X.summary(good) if good else {"runs": 0, "truth": False}
    summ["truth"] = summ["truth"] and len(good) == len(recs)
    doc = {"part": name, "branch": a.branch, "part_index": a.part, "parts": a.parts, "n_arm": N_ARM, "dry": a.dry, "params": P,
           "L": X.L_PLUS, "seeds": seeds, "flip_sha256": sha, "records": recs, "summary": summ, "wall": round(time.time() - t0, 1)}
    json.dump(doc, open(os.path.join(a.out, name + ".json"), "w"), ensure_ascii=False, indent=1)
    print(f"{name}: прогонов {len(recs)}, сухой: {a.dry}, правда:", "цела" if summ["truth"] else "ПРОВАЛЕНА (выход 1)")
    sys.exit(0 if summ["truth"] else 1)


if __name__ == "__main__":
    main()
