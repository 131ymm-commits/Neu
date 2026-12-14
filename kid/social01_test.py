"""SOCIAL-01 — повтор первой волны SOCIAL как тест (сиды 100–111; предрегистрация — docs/2026-12-14_kid_social.md, раздел «SOCIAL-01»).
python3 kid/social01_test.py <папки talk10, cut10, shuffle10, solo> [--json out.json]   |   python3 kid/social01_test.py --selftest
Гипотезы — по последней точке, точность на длинах 1–7, средняя по 8 задачам; парные разности по сидам 100–111 (все 12, иначе исход None):
  H1 синергия:          talk10 − cut10 > 0,10            — односторонняя нижняя граница > 0,10;
  H2 опора на смысл:    talk10 − он же с чужой речью на проверке (in_shuf) > 0,10;
  H3 неспецифичность:   shuffle10 − cut10 < 0,02         — односторонняя верхняя граница < 0,02;
  H4 цена уровня:       solo − talk10 > 0,10.
Граница — среднее ∓ t(1 − α; 11)·ст. откл./√12, α = 0,05/4 = 0,0125 на гипотезу (Бонферрони; общий ложный уровень серии ≤ 0,05).
Рядом — величина эффекта с 95-процентным парным t-интервалом (kid/tstat.py). «Социальный уровень установлен» — если подтверждены H1, H2 и H3."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq, paired_t
import social_read as sr

ALPHA = 0.05 / 4; SEEDS = list(range(100, 112))
HYP = [("H1", "синергия: talk10 − cut10", ("talk10", "in"), ("cut10", "in"), +1, 0.10),
       ("H2", "опора на смысл: talk10 − он же с чужой речью на проверке", ("talk10", "in"), ("talk10", "in_shuf"), +1, 0.10),
       ("H3", "неспецифичность: shuffle10 − cut10", ("shuffle10", "in"), ("cut10", "in"), -1, 0.02),
       ("H4", "цена уровня: solo − talk10", ("solo", "in"), ("talk10", "in"), +1, 0.10)]


def verdicts(runs):
    out = {"alpha_each": ALPHA, "t_quantile": tq(1 - ALPHA, len(SEEDS) - 1), "hyp": {}}
    for hid, name, x, y, sign, thr in HYP:
        if not all(set(SEEDS) <= set(sr.seeds_of(runs, a)) for a in (x[0], y[0])):
            out["hyp"][hid] = {"имя": name, "исход": None, "почему": "нет всех сидов 100–111"}; continue
        d = sr.last(runs, x[0], x[1], SEEDS) - sr.last(runs, y[0], y[1], SEEDS); m = float(d.mean())
        h = out["t_quantile"] * float(d.std(ddof=1)) / math.sqrt(len(d)); bound = m - h if sign > 0 else m + h
        out["hyp"][hid] = {"имя": name, "среднее": round(m, 4), "граница (одностор., α 0,0125)": round(bound, 4), "порог": thr,
                           "исход": int(bound > thr) if sign > 0 else int(bound < thr), "95 % парный t": paired_t(d), "сидов": len(d)}
    h = out["hyp"]; out["уровень установлен (H1, H2, H3)"] = None if any(h[k]["исход"] is None for k in ("H1", "H2", "H3")) else int(all(h[k]["исход"] for k in ("H1", "H2", "H3")))
    return out


def main(argv):
    js = argv[argv.index("--json") + 1] if "--json" in argv else None; paths = [a for a in argv if a not in ("--json", js)]
    runs = sr.load(paths); runs = {a: {s: d for s, d in r.items() if s in SEEDS} for a, r in runs.items()}
    out = verdicts(runs)
    print(f"SOCIAL-01: α на гипотезу {ALPHA}, t(1 − α; 11) = {out['t_quantile']:.4f}; сиды 100–111")
    for k, v in out["hyp"].items(): print(f"  {k}: " + json.dumps(v, ensure_ascii=False))
    print("  социальный уровень установлен (H1, H2, H3):", out["уровень установлен (H1, H2, H3)"])
    if js: json.dump(out, open(js, "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушка с известными числами: исходы — из её чисел; граница на пороге не проходит; пропавший сид даёт None."""
    import tempfile
    rng = np.random.default_rng(0); m = {"talk10": .68, "cut10": .39, "shuffle10": .388, "solo": .965}
    with tempfile.TemporaryDirectory() as d:
        for a in m:
            for s in SEEDS + [5]:  # сид 5 — первая волна, в тест не входит
                v = m[a] + rng.normal(0, .01) + (.5 if s == 5 else 0); c = {"step": 300000, "in": [v] * 8, "ood": [v] * 8}
                if a == "talk10": c["in_shuf"] = [v - .31] * 8
                json.dump({"arm": a, "seed": s, "curve": [c]}, open(os.path.join(d, f"{a}_s{s}.json"), "w"))
        runs = sr.load([d]); runs = {a: {s: x for s, x in r.items() if s in SEEDS} for a, r in runs.items()}
        out = verdicts(runs); got = {k: v["исход"] for k, v in out["hyp"].items()}
        assert got == {"H1": 1, "H2": 1, "H3": 1, "H4": 1} and out["уровень установлен (H1, H2, H3)"] == 1, got
        assert abs(out["hyp"]["H1"]["среднее"] - (m["talk10"] - m["cut10"])) < .02 and abs(out["hyp"]["H2"]["среднее"] - .31) < 1e-9
        # на пороге: разность ровно 0,10 у всех сидов, но с разбросом — граница ниже порога, исход 0
        for i, s in enumerate(SEEDS): runs["solo"][s]["curve"][-1]["in"] = [runs["talk10"][s]["curve"][-1]["in"][0] + .10 + (.01 if i % 2 else -.01)] * 8
        assert verdicts(runs)["hyp"]["H4"]["исход"] == 0
        # H3 в обратную сторону: shuffle10 заметно лучше cut10 — исход 0
        for s in SEEDS: runs["shuffle10"][s]["curve"][-1]["in"] = [runs["cut10"][s]["curve"][-1]["in"][0] + .05] * 8
        v = verdicts(runs); assert v["hyp"]["H3"]["исход"] == 0 and v["уровень установлен (H1, H2, H3)"] == 0
        del runs["cut10"][111]; v = verdicts(runs); assert v["hyp"]["H1"]["исход"] is None and v["уровень установлен (H1, H2, H3)"] is None
    assert abs(tq(1 - ALPHA, 11) - 2.5931) < 1e-3  # как в логе мощности gha_out/ksoc01_power/power.txt
    print("social01_test: самопроверка на заглушке прошла (знаки H1–H4, граница на пороге, обратный H3, пропавший сид, квантиль t)")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main(sys.argv[1:])
