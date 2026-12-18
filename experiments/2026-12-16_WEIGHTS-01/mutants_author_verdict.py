"""Мутанты автора для verdict.py (ворота 5): одна механическая правка — один мутант; убит, если test_verdict.py на нём падает.
Запуск: python3 mutants_author_verdict.py — печать «убит / жив» и итог. Мутанты проверяющего пишет он сам, не видя этих."""
import os, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__))
M = [
 ("A01", "Z_H = 4.3 ", "Z_H = 4.2 "), ("A02", "ALPHA_H = 1e-4 ", "ALPHA_H = 1e-3 "), ("A03", "Z_N = 3.719 ", "Z_N = 3.6 "),
 ("A04", "RANK_FRAC = 0.8 ", "RANK_FRAC = 0.85 "), ("A05", "MC_B = 199 ", "MC_B = 99 "), ("A06", '"kid": (0.75, 1.10)', '"kid": (0.70, 1.10)'),
 ("A07", '"twin": (0.60, 0.88)', '"twin": (0.60, 0.90)'), ("A08", "RANK_MIN = 128 ", "RANK_MIN = 160 "),
 ("A09", "all(v[w] >= Z_H for w in W2)", "all(v[w] > Z_H for w in W2)"), ("A10", "all(v[w] >= Z_H for w in W2)", 'v["kid"] >= Z_H'),
 ("A11", 'v[w] == 0 and v[w + "_B"] == MC_B', 'v[w] <= 1 and v[w + "_B"] == MC_B'), ("A12", 'v[w] == 0 and v[w + "_B"] == MC_B', "v[w] == 0"),
 ("A13", 'v[w] - .5 >= math.sqrt', 'v[w] - .5 > math.sqrt'), ("A14", '(2 * v[w + "_n"])', '(v[w + "_n"])'),
 ("A15", 'v["kid"] <= -Z_N', 'v["kid"] < -Z_N'), ("A16", 'v["point"] - Z_N * v["sd"] > 0', 'v["point"] - 1.96 * v["sd"] > 0'),
 ("A17", 'v["point"] - Z_N * v["sd"] > 0', 'v["point"] - Z_N * v["sd"] >= 0'), ("A18", "all(v[w] <= RANK_FRAC", "all(v[w] < RANK_FRAC"),
 ("A19", "CORR[w][0] <= v[w] <= CORR[w][1]", "CORR[w][0] < v[w] <= CORR[w][1]"), ("A20", 'v["kid"] > RANK_MIN', 'v["kid"] >= RANK_MIN'),
 ("A21", 'num(g(SD, k, "m10"', 'num(g(SD, k - 1, "m10"'), ("A22", 'v["b"] > v["a"]', 'v["b"] >= v["a"]'),
 ("A23", 'num(g(ST, k + 1, "excess"', 'num(g(ST, k, "excess"'), ("A24", 'v["kid"] > .5)', 'v["kid"] >= .5)'),
 ("A25", 'v["kid"] < v["twin"]', 'v["kid"] <= v["twin"]'), ("A26", 'o["triples"][k - 1] if k >= 1', 'o["triples"][k] if k >= 1'),
 ("A27", '    if T is not None and g(T, "a") != k - 1: T = None\n', ""), ("A28", "and not isinstance(x, bool) ", ""),
 ("A29", "k = idx[0] - 1;", "k = idx[0];"), ("A30", "if k >= 1]", "if k >= 0]"),
 ("A31", 'all(pr["items"][n]["pass"] is True for pr in res["pairs"])', 'any(pr["items"][n]["pass"] is True for pr in res["pairs"])'),
 ("A32", '"З2": 1 / (MC_B + 1)', '"З2": 1 / MC_B'), ("A33", 'v["kid"] < v["twin"]', 'v["twin"] < v["kid"]'),
 ("A34", '"m6", "probe_F", "z_perm"', '"m6", "ewc_F", "z_perm"'), ("A35", '"adam_units", "at_lr_lo", "all"', '"adam_units", "at_lr_hi", "all"'),
 ("A36", '"З1": math.exp(-Z_H ** 2 / 2)', '"З1": math.exp(-Z_H ** 2)'), ("A37", "return x if isinstance(x, (int, float))", "return x if isinstance(x, (float,))"),
 ("A38", 'num(g(P, "m8_kid_minus_twin", "sd"))', 'num(g(P, "m8_kid_minus_twin", "point"))'),
 ("A39", 'v[w + "_n"] > 0 and', ""), ("A41", 'RANK_FRAC * min(v[w + "_gauss"], v[w + "_shuf"])', 'RANK_FRAC * v[w + "_gauss"]'),
 ("A42", 'RANK_FRAC * min(v[w + "_gauss"], v[w + "_shuf"])', 'RANK_FRAC * max(v[w + "_gauss"], v[w + "_shuf"])'), ("A40", '"pass": (None if any(v is None for v in vals.values()) else bool(ok(vals)))', '"pass": (False if any(v is None for v in vals.values()) else bool(ok(vals)))'),
]
EQUIV = {"A13": "граница Хёфдинга — иррациональное число; «≥» и «>» различаются только на точном равенстве с плавающей точкой"}
if __name__ == "__main__":
    src = open(os.path.join(H, "verdict.py"), encoding="utf-8").read(); alive = []
    for mid, old, new in M:
        assert src.count(old) == 1, (mid, old)
        d = tempfile.mkdtemp(); open(os.path.join(d, "verdict.py"), "w", encoding="utf-8").write(src.replace(old, new))
        r = subprocess.run([sys.executable, os.path.join(H, "test_verdict.py"), d], capture_output=True, text=True, timeout=100,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        st = "убит" if r.returncode != 0 else ("жив (эквивалентен: " + EQUIV[mid] + ")" if mid in EQUIV else "ЖИВ"); print(mid, st)
        if r.returncode == 0: alive.append(mid)
    real = [m for m in alive if m not in EQUIV]
    print(f"ИТОГ: мутантов {len(M)}, убито {len(M) - len(alive)}, живых {len(alive)} (из них эквивалентных {len(alive) - len(real)}): {', '.join(real) or 'нет'}")
