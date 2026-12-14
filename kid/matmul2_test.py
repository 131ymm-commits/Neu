"""MATMUL-2, разбор теста: плечо А — g7_msb_df с уроками матриц (KID_TASKS=matmul), плечо Б — тот же малыш без них, та же волна.
python3 kid/matmul2_test.py --a ПАПКИ_А... --b ПАПКИ_Б... [--json out.json] [--selftest]
Поля решения (имена — в предрегистрации docs/2026-12-14_matmul2.md):
- solved[задача] = {k, n, cp95}: решено — точность ≥ 0,9 на обычном тесте задачи (kid2.make_tests: 100 примеров на длину 1–7); cp95 — точный интервал Клоппера — Пирсона;
- forget[мера] = {diff, lo, hi, df, p}: прежние 24 задачи, А − Б, t-интервал Уэлча 95 % (квантиль t без scipy — kid/tstat.py) и двусторонний p;
- len13_solved[задача] — средняя точность на 13 цифрах (mm_len) у сидов, где задача решена; fresh17[задача] — средняя mm_len по длинам 4–7 (свежие числа, своя выборка);
- self_new[задача] — средний самообман по сидам; struct — описательно (mm_struct).
--selftest: заглушки с известным знаком (ERRORS № 213): эффект −0,02 обязан дать diff < 0 и интервал ниже нуля, эффект 0 — интервал через ноль;
доля 18 из 20 обязана дать интервал (0,683; 0,988)."""
import glob, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import _cdf, tq

NEW = list(range(24, 29)); OLD = list(range(24)); NAMES = ["dot", "c00", "c01", "c10", "c11"]


def load(dirs):
    out = []
    for d in dirs:
        out += [json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "summary_s*.json")))]
    return sorted(out, key=lambda s: s["seed"])


def old_stats(s):
    f = s["final"]; per = f["per"]
    return {"ign": float(np.mean([1 - per[i][0] for i in OLD])), "self": float(np.mean([per[i][1] for i in OLD])),
            "ood10": float(np.mean([f["ood10_per"][i] for i in OLD])), "ood13": float(np.mean([f["ood13_per"][i] for i in OLD]))}


def welch(a, b):
    """Разность средних a − b (А − Б): точка, 95 % интервал Уэлча, df, двусторонний p."""
    a, b = np.asarray(a, float), np.asarray(b, float); va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    d = float(a.mean() - b.mean()); se = math.sqrt(va + vb)
    if se == 0: return {"diff": d, "lo": d, "hi": d, "df": float("nan"), "p": 0. if d else 1.}
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1)); h = tq(.975, df) * se; t = abs(d) / se
    p = 2 * (1 - _cdf(t, df)) if t < 60 else 0.
    return {"diff": round(d, 5), "lo": round(d - h, 5), "hi": round(d + h, 5), "df": round(df, 2), "p": round(max(p, 0.), 5)}


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def cp95(k, n):
    """Точный интервал Клоппера — Пирсона 95 % (биссекция по биномиальной функции распределения)."""
    def solve(f, lo=0., hi=1.):
        for _ in range(80):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
        return (lo + hi) / 2
    low = 0. if k == 0 else solve(lambda p: .025 - (1 - binom_cdf(k - 1, n, p)))  # P(X ≥ k | p) растёт по p: нижняя граница, где она равна 0,025
    high = 1. if k == n else solve(lambda p: binom_cdf(k, n, p) - .025)  # P(X ≤ k | p) падает по p: верхняя граница, где она равна 0,025
    return [round(low, 4), round(high, 4)]


def analyse(A, B):
    res = {"n_a": len(A), "n_b": len(B), "seeds_a": [s["seed"] for s in A], "seeds_b": [s["seed"] for s in B]}
    assert A and B and all(len(s["final"]["per"]) == 29 for s in A) and all(len(s["final"]["per"]) == 24 for s in B)
    res["solved"], res["len13_solved"], res["len10_solved"], res["fresh47"], res["self_new"], res["acc_new"] = {}, {}, {}, {}, {}, {}
    for n_, k in zip(NAMES, NEW):
        acc = np.array([s["final"]["per"][k][0] for s in A]); sol = acc >= .9; kk = int(sol.sum())
        res["solved"][n_] = {"k": kk, "n": len(A), "cp95": cp95(kk, len(A))}
        res["acc_new"][n_] = round(float(acc.mean()), 4)
        ml = [s["final"]["mm_len"][str(k)] for s in A]
        res["len13_solved"][n_] = round(float(np.mean([m["13"] for m, ok in zip(ml, sol) if ok])), 4) if kk else None
        res["len10_solved"][n_] = round(float(np.mean([m["10"] for m, ok in zip(ml, sol) if ok])), 4) if kk else None
        res["fresh47"][n_] = round(float(np.mean([np.mean([m[L] for L in ("4", "5", "6", "7")]) for m in ml])), 4)
        res["self_new"][n_] = round(float(np.mean([s["final"]["per"][k][1] for s in A])), 4)
    oa = {k: [old_stats(s)[k] for s in A] for k in ("ign", "self", "ood10", "ood13")}
    ob = {k: [old_stats(s)[k] for s in B] for k in ("ign", "self", "ood10", "ood13")}
    res["forget"] = {k: welch(oa[k], ob[k]) for k in oa}
    res["old_mean_a"] = {k: round(float(np.mean(v)), 5) for k, v in oa.items()}; res["old_mean_b"] = {k: round(float(np.mean(v)), 5) for k, v in ob.items()}
    if all("mm_struct" in s["final"] for s in A):
        res["struct"] = {n_: {q: round(float(np.mean([s["final"]["mm_struct"][str(k)][q] for s in A])), 4) for q in A[0]["final"]["mm_struct"][str(k)]} for n_, k in zip(NAMES, NEW)}
    return res


def selftest():
    r = np.random.default_rng(3)
    a, b = r.normal(.90, .008, 20), r.normal(.92, .008, 20); w = welch(a, b)
    assert w["diff"] < 0 and w["hi"] < 0 and w["p"] < .05, w  # известный знак: А хуже на 0,02
    a, b = r.normal(.92, .008, 20), r.normal(.92, .008, 20); w0 = welch(a, b)
    assert w0["lo"] < 0 < w0["hi"], w0
    # сверка Уэлча с ручным расчётом при равных дисперсиях и равных n: df = 2n − 2 и тот же интервал, что у пулированного t
    x, y = np.array([1., 2, 3, 4]), np.array([2., 3, 4, 5]); wx = welch(x, y)
    assert abs(wx["df"] - 6) < 1e-9 and abs(wx["diff"] + 1) < 1e-9 and abs(wx["hi"] - (-1 + tq(.975, 6) * math.sqrt(2 * x.var(ddof=1) / 4))) < 1e-4, wx
    c = cp95(18, 20); assert abs(c[0] - .683) < 2e-3 and abs(c[1] - .988) < 2e-3, c  # табличный интервал Клоппера — Пирсона
    assert cp95(0, 10) == [0., round(1 - .025 ** .1, 4)] and cp95(10, 10)[1] == 1.
    print(f"самопроверка: −0,02 → разность {w['diff']:+.4f} [{w['lo']:+.4f}; {w['hi']:+.4f}], p {w['p']}; 0 → [{w0['lo']:+.4f}; {w0['hi']:+.4f}]; "
          f"Уэлч = пулированный t при равных дисперсиях; 18 из 20 → {c}")


def main():
    args = sys.argv[1:]
    if "--selftest" in args: selftest(); return
    def take(flag):
        i = args.index(flag); j = i + 1
        while j < len(args) and not args[j].startswith("--"): j += 1
        return args[i + 1:j]
    A, B = load(take("--a")), load(take("--b")); res = analyse(A, B)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if "--json" in args: json.dump(res, open(args[args.index("--json") + 1], "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
