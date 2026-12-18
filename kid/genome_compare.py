"""GENOME: сравнение ветвей имитаций удвоения генома и исходы ожиданий Z1–Z13 (docs/2026-12-14_kid_genome.md; ожидания — до запуска).
python3 kid/genome_compare.py --dir ПАПКА   — в папке json разбора kid/matmul2_read.py: pilot, dup и grow (ветви волны DUP) и g_* (.json)
python3 kid/genome_compare.py --selftest     — проверка порогов на заглушках с известным ответом
R(ветвь) — среднее по 5 новым задачам и сидам точности на длинах 4–7 (real47); «старые 10» — среднее по 24 прежним задачам на 10 цифрах.
Сравнения описательные: разность средних, 95 % интервал Уэлча и парный по общим сидам (у всех ветвей сиды 90–99)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matmul2_test import welch
from dup_compare import rseed, paired

G = ("g_frac_div", "g_frac_rand", "g_mut", "g_dup_mut", "g_ssd_imp", "g_ssd_rand", "g_ssd_drip", "g_dup_early", "g_dup3", "g_grow_mut")
ARMS = ("pilot", "dup", "grow") + G


def verdicts(J):
    R = {k: rseed(J[k]) for k in ARMS}; m = {k: float(np.mean(list(R[k].values()))) for k in ARMS}
    o10 = {k: float(np.mean(J[k]["old_with"]["ood10"])) for k in ARMS}
    dm = J["g_dup_mut"]["genome"]; fd = J["g_frac_div"]["genome"]
    sub = sum((r.get("excl_A", 0) + r.get("excl_B", 0)) >= 3 for r in dm)
    ck = sum(r["conn_kept"] is not None and r["conn_kept"] > r["conn_all"] for r in fd)
    buf_dup, buf_90, buf_grow = o10["dup"] - o10["g_dup_mut"], o10["pilot"] - o10["g_mut"], o10["grow"] - o10["g_grow_mut"]
    Y = [("Z1", "R(frac_div) − R(frac_rand) ≥ 0,02", m["g_frac_div"] - m["g_frac_rand"] >= .02, f"{m['g_frac_div'] - m['g_frac_rand']:+.4f}"),
         ("Z2", "R(frac_div) ≥ R(dup) − 0,03", m["g_frac_div"] >= m["dup"] - .03, f"{m['g_frac_div'] - m['dup']:+.4f}"),
         ("Z3", "копии смягчают мутации: [старые 10: dup − dup_mut] < [пилот − mut]", buf_dup < buf_90, f"{buf_dup:+.4f} против {buf_90:+.4f}"),
         ("Z4", "dup_mut: ≥ 3 задачи «у одной копии» хотя бы в 5 сидах из 10", sub >= 5, f"{sub} из {len(dm)}"),
         ("Z5", "frac_div: связность сохранённых генов выше средней хотя бы в 7 сидах из 10", ck >= 7, f"{ck} из {len(fd)}"),
         ("Z6", "R(ssd_imp) − R(ssd_rand) ≥ 0,02", m["g_ssd_imp"] - m["g_ssd_rand"] >= .02, f"{m['g_ssd_imp'] - m['g_ssd_rand']:+.4f}"),
         ("Z7", "R(ssd_rand) ≤ R(dup) − 0,02", m["g_ssd_rand"] <= m["dup"] - .02, f"{m['g_ssd_rand'] - m['dup']:+.4f}"),
         ("Z8", "|R(ssd_drip) − R(dup)| < 0,03", abs(m["g_ssd_drip"] - m["dup"]) < .03, f"{m['g_ssd_drip'] - m['dup']:+.4f}"),
         ("Z9", "R(dup_early) − R(dup) ≥ 0,03", m["g_dup_early"] - m["dup"] >= .03, f"{m['g_dup_early'] - m['dup']:+.4f}"),
         ("Z10", "R(dup3) ≥ R(dup) − 0,03", m["g_dup3"] >= m["dup"] - .03, f"{m['g_dup3'] - m['dup']:+.4f}"),
         ("Z11", "dup3: старые 10 ≥ пилот − 0,02", o10["g_dup3"] >= o10["pilot"] - .02, f"{o10['g_dup3'] - o10['pilot']:+.4f}"),
         ("Z12", "mut: старые 10 ≤ пилот − 0,03", o10["g_mut"] <= o10["pilot"] - .03, f"{o10['g_mut'] - o10['pilot']:+.4f}"),
         ("Z13", "копии смягчают мутации лучше новых нейронов: [старые 10: dup − dup_mut] < [grow − grow_mut]", buf_dup < buf_grow, f"{buf_dup:+.4f} против {buf_grow:+.4f}")]
    return R, m, o10, Y


def main(d):
    J = {k: json.load(open(os.path.join(d, f"{k}.json"))) for k in ARMS}
    R, m, o10, Y = verdicts(J); out = {"R": m, "old_ood10": o10, "Y": [{"id": a, "text": b, "held": bool(c), "value": e} for a, b, c, e in Y], "diff": {}}
    print("R(ветвь) — среднее по 5 новым задачам и сидам точности 4–7; по задачам dot c00 c01 c10 c11; старые 24 на 10 цифрах:")
    for k in ARMS:
        per = [np.mean(J[k]["real47"][t]) for t in ("dot", "c00", "c01", "c10", "c11")]
        print(f"  {k:12s}: R {m[k]:.4f}  ({' '.join(f'{x:.3f}' for x in per)}); сидов {len(R[k])}; старые 10 {o10[k]:.4f}")
    print("\nРазности R (описательно): Уэлч и парный по общим сидам, 95 %:")
    for a, b in (("g_frac_div", "g_frac_rand"), ("g_frac_div", "dup"), ("g_dup_mut", "g_mut"), ("g_ssd_imp", "g_ssd_rand"), ("g_ssd_rand", "dup"),
                 ("g_ssd_drip", "dup"), ("g_dup_early", "dup"), ("g_dup3", "dup"), ("dup", "pilot"), ("g_mut", "pilot"), ("g_dup_mut", "g_grow_mut")):
        if min(len(R[a]), len(R[b])) < 2: print(f"  {a} − {b}: {m[a] - m[b]:+.4f} (меньше 2 сидов — без интервала)"); continue
        w = welch(list(R[a].values()), list(R[b].values())); p = paired(R[a], R[b]); out["diff"][f"{a}-{b}"] = {"welch": w, "paired": p}
        print(f"  {a} − {b}: {w['diff']:+.4f} [{w['lo']:+.4f}; {w['hi']:+.4f}] (Уэлч); парный {p.get('diff', float('nan')):+.4f} [{p.get('lo', float('nan')):+.4f}; {p.get('hi', float('nan')):+.4f}], сидов {p['n']}")
    print("\nОжидания (до запуска):")
    for a, b, c, e in Y: print(f"  {a}: {b} — {'сбылось' if c else 'не сбылось'}  [{e}]")
    json.dump(out, open(os.path.join(d, "genome_compare.json"), "w"), ensure_ascii=False, indent=1)


def selftest():
    rng = np.random.default_rng(2); seeds = list(range(90, 100))
    def arm(level, ood=.86, excl=0, ckept=1.0, call=1.0, gen=False):
        r47 = {t: (np.full(10, level) + rng.normal(0, 1e-4, 10)).tolist() for t in ("dot", "c00", "c01", "c10", "c11")}
        j = {"seeds": seeds, "real47": r47, "old_with": {"ood10": [ood] * 10}}
        if gen: j["genome"] = [{"seed": s, "excl_A": excl, "excl_B": 0, "conn_kept": ckept, "conn_all": call} for s in seeds]
        return j
    ok = True
    def chk(name, J, want):
        nonlocal ok; got = {a: bool(c) for a, _, c, _ in verdicts(J)[3]}; bad = {k: got[k] for k in want if got[k] != want[k]}
        ok &= not bad; print(("OK  " if not bad else "ПРОВАЛ ") + name + (f" {bad}" if bad else ""))
    base = dict(pilot=arm(.40), dup=arm(.45), g_frac_div=arm(.45, gen=True, ckept=1.2), g_frac_rand=arm(.42, gen=True), g_mut=arm(.38, ood=.80, gen=True),
                g_dup_mut=arm(.44, ood=.84, excl=3, gen=True), g_ssd_imp=arm(.445, gen=True), g_ssd_rand=arm(.42, gen=True), g_ssd_drip=arm(.46, gen=True),
                g_dup_early=arm(.49), g_dup3=arm(.43, ood=.85), grow=arm(.45), g_grow_mut=arm(.44, ood=.83, gen=True))
    chk("пороги «да»: Z1 +0,03, Z2 0, Z3 0,02 < 0,06, Z4 3, Z5 1,2 > 1, Z6 +0,025, Z7 −0,03, Z8 +0,01, Z9 +0,04, Z10 −0,02, Z11 −0,01, Z12 −0,06, Z13 0,02 < 0,03", base,
        {f"Z{i}": True for i in range(1, 14)})
    J = dict(base, g_frac_div=arm(.43, gen=True, ckept=.9), g_dup_mut=arm(.44, ood=.78, excl=2, gen=True), g_ssd_imp=arm(.43, gen=True), g_ssd_rand=arm(.44, gen=True),
             g_ssd_drip=arm(.49, gen=True), g_dup_early=arm(.47), g_dup3=arm(.41, ood=.83), g_mut=arm(.38, ood=.88, gen=True), g_grow_mut=arm(.44, ood=.85, gen=True))
    chk("пороги «нет»: Z1 +0,01, Z2 −0,02 (да), Z3, Z4 2, Z5, Z6 −0,01, Z7 −0,01, Z8 +0,04, Z9 +0,02, Z10 −0,04, Z11 −0,03, Z12 +0,02, Z13 0,08 > 0,01", J,
        {"Z1": False, "Z2": True, "Z3": False, "Z4": False, "Z5": False, "Z6": False, "Z7": False, "Z8": False, "Z9": False, "Z10": False, "Z11": False, "Z12": False, "Z13": False})
    print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[sys.argv.index("--dir") + 1])
