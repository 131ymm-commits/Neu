"""Самопроверка verdict.py (WEIGHTS-01) на заглушке wdiary.json: каждый критерий — на пороге, по обе стороны порога, без данных;
выбор пары по пути снимка; индексы тройки, дня и строки начала; два дня. Запуск: python3 test_verdict.py [ПАПКА_С_verdict.py] —
последняя строка «ИТОГ: всё прошло»."""
import copy, json, math, os, sys, tempfile
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)))
import verdict as V

FAILS = []
def check(name, ok, info=""):
    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAILS.append(name))


def pair(i, ok=True):
    w = lambda kid: {"nulls": {"m2": {"mc_ge_S": 0, "mc_B": 199}, "adam_units": {"at_lr_lo": {"all": .9 if kid else .7}},
                               "m4_bases": {"sign_p": {"agree": .56, "n": 200000}, "sign_p_perp": {"agree": .51}}},
                     "m6": {"probe_F": {"z_perm": -40., "spearman_F_absD": -.1 if kid else .05}},
                     "m3": {"n": {"delta": {"eff_rank": 60.}, "gauss": {"eff_rank": 120.}, "shuffled": {"eff_rank": 110.}}}, "m3f_task": {"select": {"func_rank": 192}}}
    return {"a": i, "b": i + 1, "day_a": 1000 + i, "day_b": 1001 + i, "grows_in_pair": False, "kid": w(True), "twin": w(False),
            "m8_kid_minus_twin": {"point": .02, "sd": .001}}


def base():
    return {"chain": [{"path": f"gha_out/d{i}/state"} for i in range(4)], "pairs": [pair(i) for i in range(3)],
            "triples": [{"a": i, "kid": {"radial": {"z_all": 30.}}, "twin": {"radial": {"z_all": 20.}}} for i in range(2)],
            "same_day": [{"m10": {"aligned_fixed": 1.3 + .01 * i}} for i in range(4)],
            "start": {"rows": [{"i": 0}] + [{"i": i, "excess": {"kid": .01, "twin": -.01}} for i in range(1, 4)]}}


K = 2  # проверяемая пара: снимки 2 → 3, тройка 1
def run(o, k=K): return V.items(o, k)
def setp(o, path, val):
    d = o
    for x in path[:-1]: d = d[x]
    d[path[-1]] = val
    return o
def one(o, name, k=K): return run(o, k)[name]["pass"]

it0 = run(base())
check("0 базовая заглушка: все 12 критериев пройдены", all(v["pass"] is True for v in it0.values()) and list(it0) == ["З1", "З2", "З3", "З4", "З5", "З6", "П1", "П2", "П3", "П4", "П5", "П6"], f"{[(n, v['pass']) for n, v in it0.items()]}")
check("0а уровни законов: З1 = exp(−4,3²/2), З2 = 1/200, З3–З5 = 1e-4, З6 нет; прогнозы — без уровня",
      abs(it0["З1"]["alpha"] - math.exp(-4.3 ** 2 / 2)) < 1e-15 and it0["З2"]["alpha"] == 1 / 200 and it0["З3"]["alpha"] == it0["З4"]["alpha"] == it0["З5"]["alpha"] == 1e-4
      and it0["З6"]["alpha"] is None and all(it0[n]["alpha"] is None and not it0[n]["law"] for n in ("П1", "П2", "П3", "П4", "П5", "П6")) and all(it0[n]["law"] for n in ("З1", "З2", "З3", "З4", "З5", "З6")))

# порог и сторона порога: (критерий, путь, значение «проходит», значение «не проходит»)
T = ["triples", K - 1]; P = ["pairs", K]
n3 = 200000; t3 = math.sqrt(math.log(1e4) / (2 * n3))
cases = [
    ("З1 малыш z на пороге 4,3 — да, ниже — нет", "З1", T + ["kid", "radial", "z_all"], 4.3, 4.2999),
    ("З1 близнец", "З1", T + ["twin", "radial", "z_all"], 4.3, 4.2999),
    ("З2 малыш: ни одна выборка не выше — да, одна — нет", "З2", P + ["kid", "nulls", "m2", "mc_ge_S"], 0, 1),
    ("З2 близнец", "З2", P + ["twin", "nulls", "m2", "mc_ge_S"], 0, 1),
    ("З2 число выборок 199 — да, 198 — нет", "З2", P + ["kid", "nulls", "m2", "mc_B"], 199, 198),
    ("З3 малыш на границе Хёфдинга — да, чуть ниже — нет", "З3", P + ["kid", "nulls", "m4_bases", "sign_p", "agree"], .5 + t3 + 1e-12, .5 + t3 - 1e-9),
    ("З3 близнец", "З3", P + ["twin", "nulls", "m4_bases", "sign_p", "agree"], .5 + t3 + 1e-12, .5 + t3 - 1e-9),
    ("З3 n входит в границу: при n 1000 та же доля — нет", "З3", P + ["kid", "nulls", "m4_bases", "sign_p", "n"], n3, 1000),
    ("З3 n = 0 — не пройден, без исключения", "З3", P + ["kid", "nulls", "m4_bases", "sign_p", "n"], n3, 0),
    ("З4 z перестановки −3,719 — да, −3,718 — нет", "З4", P + ["kid", "m6", "probe_F", "z_perm"], -3.719, -3.718),
    ("З5 точка − 3,719·ст. откл. > 0 — да, = 0 — нет", "З5", P + ["m8_kid_minus_twin", "point"], .00372, .003719),
    ("З6 малыш: 0,8 меньшего нуля (перемешанный 110) — да, чуть выше — нет", "З6", P + ["kid", "m3", "n", "delta", "eff_rank"], 88., 88.001),
    ("З6 близнец", "З6", P + ["twin", "m3", "n", "delta", "eff_rank"], 88., 88.001),
    ("З6 гаусс ниже перемешанного — порог по гауссу", "З6", P + ["kid", "m3", "n", "gauss", "eff_rank"], 75., 74.99),
    ("З6 перемешанный входит в порог", "З6", P + ["kid", "m3", "n", "shuffled", "eff_rank"], 75., 74.99),
    ("П1 малыш: границы коридора 0,75 и 1,10 — да", "П1", P + ["kid", "nulls", "adam_units", "at_lr_lo", "all"], .75, .7499),
    ("П1 малыш: верх 1,10", "П1", P + ["kid", "nulls", "adam_units", "at_lr_lo", "all"], 1.10, 1.1001),
    ("П1 близнец: низ 0,60", "П1", P + ["twin", "nulls", "adam_units", "at_lr_lo", "all"], .60, .5999),
    ("П1 близнец: верх 0,88", "П1", P + ["twin", "nulls", "adam_units", "at_lr_lo", "all"], .88, .8801),
    ("П2 ранг 160 — да, 128 — нет", "П2", P + ["kid", "m3f_task", "select", "func_rank"], 160, 128),
    ("П3 М10 конца пары выше начала — да, равно — нет", "П3", ["same_day", K + 1, "m10", "aligned_fixed"], 1.3201, 1.32),
    ("П4 избыток малыша > 0 — да, 0 — нет", "П4", ["start", "rows", K + 1, "excess", "kid"], 1e-9, 0.),
    ("П5 sign(p⊥) > 0,5 — да, 0,5 — нет", "П5", P + ["kid", "nulls", "m4_bases", "sign_p_perp", "agree"], .5000001, .5),
    ("П6 малыш ниже близнеца — да, равен — нет", "П6", P + ["kid", "m6", "probe_F", "spearman_F_absD"], .0499, .05),
]
for name, crit, path, good, bad in cases:
    a, b = one(setp(base(), path, good), crit), one(setp(base(), path, bad), crit)
    others = run(setp(base(), path, bad)); rest = all(v["pass"] is True for n, v in others.items() if n != crit)
    check(name, a is True and b is False and rest, f"{a} {b} {rest}")
    c = one(setp(base(), path, None), crit)
    check(name.split(" ")[0] + " нет данных → None (не пройден)", c is None, f"{c}")

# индексы: тройка k − 1, дни k и k + 1, строка начала k + 1
check("И1 З1 берёт тройку k − 1: порча тройки k − 2 не мешает", one(setp(base(), ["triples", K - 2, "kid", "radial", "z_all"], 0.), "З1") is True)
o = base(); o["triples"][K - 1]["a"] = 0
check("И2 З1: тройка с чужим началом не годится (нет данных)", one(o, "З1") is None)
o = base(); del o["triples"][K - 1]
check("И3 З1: тройки k − 1 нет — нет данных", one(o, "З1") is None)
check("И4 П3 сравнивает дни k и k + 1: порча дня k − 1 не мешает", one(setp(base(), ["same_day", K - 1, "m10", "aligned_fixed"], 9.), "П3") is True)
check("И5 П3: М10 дня k выше дня k + 1 — нет", one(setp(base(), ["same_day", K, "m10", "aligned_fixed"], 1.4), "П3") is False)
check("И6 П4 берёт строку k + 1: порча строки k не мешает", one(setp(base(), ["start", "rows", K, "excess", "kid"], -1.), "П4") is True)
check("И7 П4: избыток близнеца не участвует", one(setp(base(), ["start", "rows", K + 1, "excess", "twin"], -5.), "П4") is True)
check("И8 пара 0 без тройки: З1 — нет данных", one(base(), "З1", k=0) is None)
check("И9 значения — не bool и не NaN", one(setp(base(), T + ["kid", "radial", "z_all"], True), "З1") is None and one(setp(base(), T + ["kid", "radial", "z_all"], float("nan")), "З1") is None)

# выбор пары по пути и два дня
o = base()
check("В1 путь второго снимка → пара", V.pair_index(o, "gha_out/d3/state") == 2 and V.pair_index(o, "gha_out/d1/state") == 0)
for bad in ("gha_out/d0/state", "gha_out/d9/state"):
    try: V.pair_index(o, bad); ok = False
    except AssertionError: ok = True
    check(f"В2 путь {bad} — отказ", ok)
o2 = base(); o2["chain"][1]["path"] = "gha_out/d3/state"
try: V.pair_index(o2, "gha_out/d3/state"); ok = False
except AssertionError: ok = True
check("В3 путь дважды в цепочке — отказ", ok)
d = tempfile.mkdtemp(); f = os.path.join(d, "w.json"); o = base(); setp(o, ["pairs", 1, "kid", "m6", "probe_F", "z_perm"], -1.)
json.dump(o, open(f, "w")); r = V.main([f, "gha_out/d2/state", "gha_out/d3/state", "--out", os.path.join(d, "v.json")])
check("В4 два дня: закон держится, только если прошёл оба", r["both"]["З4"] is False and r["both"]["З1"] is True and [p["k"] for p in r["pairs"]] == [1, 2]
      and json.load(open(os.path.join(d, "v.json")))["both"] == r["both"])
r1 = V.main([f, "gha_out/d3/state"])
check("В5 один день — без строки «держится»", "both" not in r1 and r1["pairs"][0]["day_b"] == 1003)
ra = V.main([f, "--all"])
check("В6 --all: пары с тройкой (k ≥ 1), счёт прошедших", [p["k"] for p in ra["pairs"]] == [1, 2] and ra["counts"]["З4"] == [1, 2] and ra["counts"]["З1"] == [2, 2])
import shutil; shutil.rmtree(d, ignore_errors=True)
print("ИТОГ: всё прошло" if not FAILS else f"ИТОГ: сбои — {', '.join(FAILS)}")
sys.exit(1 if FAILS else 0)
