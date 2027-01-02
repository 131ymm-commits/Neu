"""DUP: сравнение ветвей разведки и исходы ожиданий Y1–Y12 (docs/2026-12-14_kid_dup.md; ожидания — коммит edee6730, до запуска).
python3 kid/dup_compare.py --dir ПАПКА   — в папке json разбора kid/matmul2_read.py: pilot, h180, dup, dup0, dup2, grow (.json)
python3 kid/dup_compare.py --selftest     — проверка порогов на заглушках с известным ответом
R(ветвь) — среднее по 5 новым задачам и сидам точности на длинах 4–7 (real47). Сравнения описательные: разность средних,
95 % интервал Уэлча и парный по общим сидам (сиды у всех ветвей 90–99; до удвоения dup, dup0, grow живут как пилот)."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matmul2_test import welch
from tstat import tq

ARMS = ("pilot", "h180", "dup", "dup0", "dup2", "grow")


def rseed(r):
    """Вектор по сидам: среднее по 5 новым задачам точности 4–7."""
    t = np.array([r["real47"][k] for k in ("dot", "c00", "c01", "c10", "c11")], float)
    return dict(zip(r["seeds"], t.mean(0).tolist()))


def paired(a, b):  # по общим сидам: a − b, 95 % интервал парного t
    s = sorted(set(a) & set(b)); d = np.array([a[x] - b[x] for x in s])
    if len(d) < 2: return {"n": len(d), "diff": float(d.mean()) if len(d) else float("nan")}
    h = tq(.975, len(d) - 1) * d.std(ddof=1) / math.sqrt(len(d))
    return {"n": len(d), "diff": round(float(d.mean()), 5), "lo": round(float(d.mean() - h), 5), "hi": round(float(d.mean() + h), 5)}


def verdicts(J):
    R = {k: rseed(J[k]) for k in ARMS}; m = {k: float(np.mean(list(R[k].values()))) for k in ARMS}
    dr = {r["seed"]: r for r in J["dup"]["dup"]}; d0 = {r["seed"]: r for r in J["dup0"]["dup"]}
    solved = int(sum(v >= .9 for k in ("dot", "c00", "c01", "c10", "c11") for v in J["dup"]["real47"][k]))
    o10 = {k: float(np.mean(J[k]["old_with"]["ood10"])) for k in ARMS}
    same = J["dup"].get("predup_same", [])
    Y = [("Y1", "R(dup) − R(пилот) ≥ 0,05", m["dup"] - m["pilot"] >= .05, f"{m['dup']:.4f} − {m['pilot']:.4f} = {m['dup'] - m['pilot']:+.4f}"),
         ("Y2", "|R(dup0) − R(пилот)| < 0,05", abs(m["dup0"] - m["pilot"]) < .05, f"{m['dup0'] - m['pilot']:+.4f}"),
         ("Y3", "R(dup) − R(dup0) ≥ 0,03", m["dup"] - m["dup0"] >= .03, f"{m['dup'] - m['dup0']:+.4f}"),
         ("Y4", "wdiv: наиб. у dup0 < 1e-3 и наим. у dup > 0,05",
          max(r["wdiv"] for r in d0.values()) < 1e-3 and min(r["wdiv"] for r in dr.values()) > .05,
          f"dup0 наиб. {max(r['wdiv'] for r in d0.values()):.2e}; dup наим. {min(r['wdiv'] for r in dr.values()):.3f}"),
         ("Y5", "dup: старые 10 ≥ пилот − 0,02", o10["dup"] >= o10["pilot"] - .02, f"{o10['dup']:.4f} против {o10['pilot']:.4f} ({o10['dup'] - o10['pilot']:+.4f})"),
         ("Y6", "R(dup2) ≥ R(dup) − 0,03", m["dup2"] >= m["dup"] - .03, f"{m['dup2'] - m['dup']:+.4f}"),
         ("Y7", "R(dup) ≥ R(h180) − 0,03", m["dup"] >= m["h180"] - .03, f"{m['dup'] - m['h180']:+.4f}"),
         ("Y8", "|R(dup) − R(grow)| < 0,03", abs(m["dup"] - m["grow"]) < .03, f"{m['dup'] - m['grow']:+.4f}"),
         ("Y9", "неофункционализация у dup ≤ 2 сидов", sum(r["neo"] for r in dr.values()) <= 2, f"{sum(r['neo'] for r in dr.values())} из {len(dr)}"),
         ("Y10", "канал: средний canc > 2 хотя бы в 5 сидах", sum(r["canc_mean"] > 2 for r in dr.values()) >= 5,
          f"{sum(r['canc_mean'] > 2 for r in dr.values())} из {len(dr)}; canc ср. по сидам {np.mean([r['canc_mean'] for r in dr.values()]):.2f}"),
         ("Y11", "dup решает ≥ 5 пар задача × сид из 50", solved >= 5, f"{solved} из {5 * len(J['dup']['seeds'])}"),
         ("Y12", "dup: журнал до удвоения = пилот бит в бит ≥ 8 сидов из 10", sum(bool(x[1]) for x in same) >= 8, f"{sum(bool(x[1]) for x in same)} из {len(same)}")]
    return R, m, o10, Y


def main(d):
    J = {k: json.load(open(os.path.join(d, f"{k}.json"))) for k in ARMS}
    R, m, o10, Y = verdicts(J); out = {"R": m, "old_ood10": o10, "Y": [{"id": a, "text": b, "held": bool(c), "value": e} for a, b, c, e in Y], "diff": {}}
    print("R(ветвь) — среднее по 5 новым задачам и сидам точности 4–7; по задачам: dot c00 c01 c10 c11; старые 24 на 10 цифрах:")
    for k in ARMS:
        per = [np.mean(J[k]["real47"][t]) for t in ("dot", "c00", "c01", "c10", "c11")]
        print(f"  {k:6s}: R {m[k]:.4f}  ({' '.join(f'{x:.3f}' for x in per)}); сидов {len(R[k])}; старые 10 {o10[k]:.4f}")
    print("\nРазности (описательно): Уэлч и парный по общим сидам, 95 %:")
    for a, b in (("dup", "pilot"), ("dup0", "pilot"), ("dup", "dup0"), ("dup2", "dup"), ("dup", "h180"), ("dup", "grow"), ("grow", "pilot"), ("h180", "pilot")):
        if min(len(R[a]), len(R[b])) < 2: print(f"  R {a} − {b}: {m[a] - m[b]:+.4f} (меньше 2 сидов — без интервала)"); continue
        w = welch(list(R[a].values()), list(R[b].values())); p = paired(R[a], R[b]); out["diff"][f"{a}-{b}"] = {"welch": w, "paired": p}
        print(f"  R {a} − {b}: {w['diff']:+.4f} [{w['lo']:+.4f}; {w['hi']:+.4f}] (Уэлч); парный {p.get('diff', float('nan')):+.4f} [{p.get('lo', float('nan')):+.4f}; {p.get('hi', float('nan')):+.4f}], сидов {p['n']}")
    print("\nОжидания (до запуска, edee6730):")
    for a, b, c, e in Y: print(f"  {a}: {b} — {'сбылось' if c else 'не сбылось'}  [{e}]")
    json.dump(out, open(os.path.join(d, "compare.json"), "w"), ensure_ascii=False, indent=1)


def selftest():
    rng = np.random.default_rng(1); seeds = list(range(90, 100))
    def arm(level, ood=.86, wd=.3, canc=1.2, neo=0, same=10, solved=0):
        r47 = {t: (np.full(10, level) + rng.normal(0, 1e-4, 10)).clip(0, .89).tolist() for t in ("dot", "c00", "c01", "c10", "c11")}
        for i in range(solved): r47["dot"][i] = .95
        rows = [{"seed": s, "wdiv": wd, "canc_mean": canc, "neo": i < neo} for i, s in enumerate(seeds)]
        return {"seeds": seeds, "real47": r47, "old_with": {"ood10": [ood] * 10}, "dup": rows, "predup_same": [[s, i < same] for i, s in enumerate(seeds)]}
    ok = True
    def chk(name, J, want):
        nonlocal ok; got = {a: bool(c) for a, _, c, _ in verdicts(J)[3]}; bad = {k: got[k] for k in want if got[k] != want[k]}
        ok &= not bad; print(("OK  " if not bad else "ПРОВАЛ ") + name + (f" {bad}" if bad else ""))
    base = dict(pilot=arm(.40), h180=arm(.45), dup=arm(.46, wd=.3), dup0=arm(.41, wd=1e-6), dup2=arm(.44), grow=arm(.45))
    chk("порог Y1 сверху (+0,06), Y2 (+0,01), Y3 (+0,05), Y4, Y6 (−0,02), Y7 (+0,01), Y8 (+0,01)", base,
        {"Y1": True, "Y2": True, "Y3": True, "Y4": True, "Y6": True, "Y7": True, "Y8": True})
    J = dict(base, dup=arm(.44, wd=.3), dup0=arm(.46, wd=2e-3), dup2=arm(.40), grow=arm(.48))
    chk("порог Y1 снизу (+0,04), Y3 (−0,02), Y4 (dup0 2e-3), Y6 (−0,04), Y7 (−0,01 при пороге −0,03 → да), Y8 (−0,04)", J,
        {"Y1": False, "Y3": False, "Y4": False, "Y6": False, "Y7": True, "Y8": False})
    J = dict(base, dup=arm(.46, ood=.83, neo=3, canc=2.5, same=7, solved=5, wd=.04))
    chk("Y4 (dup 0,04), Y5 (−0,03), Y9 (3), Y10 (10 сидов > 2), Y11 (5), Y12 (7)", J,
        {"Y4": False, "Y5": False, "Y9": False, "Y10": True, "Y11": True, "Y12": False})
    J = dict(base, dup=arm(.46, ood=.85, neo=2, canc=1.9, same=8, solved=4))
    chk("Y5 (−0,01), Y9 (2), Y10 (0), Y11 (4), Y12 (8)", J, {"Y5": True, "Y9": True, "Y10": False, "Y11": False, "Y12": True})
    print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[sys.argv.index("--dir") + 1])
