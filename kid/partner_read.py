"""Сводка SOCIAL-3 — вырастить мозг или добавить партнёра (kid/partner.py; устройство и ожидания — docs/2026-12-15_kid_partner.md).
python3 kid/partner_read.py <папки с {ветвь}_s{сид}.json ...> [--ceiling потолок.json] [--json out.json] [--final 300000] [--early 30000] [--steps1 100000] [--seeds 12,13,14 — только сухой прогон;
шаги, отличные от PREREG, — только с --seeds]
python3 kid/partner_read.py --selftest
«Точность» — средняя по 8 новым задачам на длинах 1–7 (new_in) в последней точке; последняя точка должна быть шагом --final.
Интервал — парный t по сидам 0–11 (своя paired_t: ddof 1, квантиль t₀,₉₇₅ из kid/tstat.py, 10 знаков): у ветвей одного сида одно детство (отпечаток child_sha; все ветви сида —
в одном задании) и один поток данных новых уроков. Берутся только сиды 0–11.
Исход ожидания — из трёх значений (по проверке кода до запуска): 1 — весь интервал на предсказанной стороне порога, 0 — весь на другой,
None — интервал накрывает порог или нет всех сидов. Исход решается по неокруглённому интервалу (10 знаков — только чтобы снять шум плавающей
точки при точном равенстве; печать — 4 знака): при округлении до 4 знаков у «≥» была бы ложная 1 в полосе 5·10⁻⁵ ниже порога (проверка кода, находка 4).
Ожидания о точке перехода V1–V3 — тоже из трёх значений (проверка кода, находка 2): по 95-процентному интервалу бутстрепа v* (цензура: «выше 1» —
+∞, «ниже 0» — −∞): 1 — интервал внутри окна, 0 — весь вне окна по одну сторону, иначе None; V2 — по парным повторам (те же выборки сидов):
1 — «сильные выше слабых» в ≥ 97,5 % повторов, 0 — «не выше» в ≥ 97,5 %, иначе None. Исход по точке v* печатается рядом, описательно.
Замок — все исходы None: отпечатки детства у сида расходятся, у разных сидов одно детство, ветвь и сид есть в двух файлах или цепочка (шаги,
маски, v, порядок задач) не как в PREREG. Исходы в калибровку не идут (calib_ok) при замке, не той последней точке, неполных сидах (проверка
кода, находка 10), сухом прогоне (сиды не 0–11), без потолка (второй раунд проверки, находки 1–2) и при ложной посылке ожиданий: сборка
не сохранила функцию A (S2) или детство не выучено (S3 — среднее по сидам ниже 0,8; находка 3). Тогда прогон повторяется под новыми именами
заданий, а при ложной посылке — после исправления и новой регистрации. Проверки исправности (S1–S4) — не в калибровку; S1 и S4 на неё не влияют.
Типы задач заданы до запуска:
- по тому, что нужно из b одиночке (по проверке кода): последняя цифра — (a+b), (a·b), (a−b) mod 10; часть цифр — a > b, 2×2; все цифры —
  переносы, Σ aₜbₜ; a ≡ b (mod 9) — отдельно (в лестнице у всех ступеней на уровне угадывания 0,91);
- по тому, где партнёр-клетки слабы в лестнице (cellsd и cells при M — 0,64–0,78 на Σ aₜbₜ и 2×2 и 0,997–1,0 на остальных, кроме mod 9):
  «партнёр силён» — (a+b), (a·b), (a−b), a > b, переносы; «партнёр слаб» — Σ aₜbₜ, 2×2.
Точка перехода v* — видимость b, при которой рост сравнивается с партнёром: по средним кривым grow_v (v = 0; 0,5; 0,75; 0,9; 0,95; 1)
линейная интерполяция между соседними v, от v = 1 вниз до первой точки, где рост проигрывает. «выше 1» — рост проигрывает и при v = 1;
«ниже 0» — не проигрывает и при v = 0. Бутстреп сидов — 2 000 повторов, поток 0, процентильный. Две записи: «интервал 95 % (цензура ±∞)» —
для исходов V; «бутстреп 2,5–50–97,5 %» — описательно («выше 1» как 1, «ниже 0» как 0, их доли печатаются). Покрытие процентильного интервала
при 12 сидах не проверялось. По задаче v* даётся, только если партнёр выше угадывания на ≥ 0,05.
Потолок по информации (kid/partner_ceiling.py, если дан): доля потолка у роста; нулевая точка перехода — где «потолок(v) − (1 − grow100)»
сравнивается с партнёром (рост теряет до потолка столько же, сколько при полном зрении)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq


def paired_t(d, p=.975):
    """Как paired_t в kid/tstat.py ([среднее, нижняя, верхняя]; ddof 1, t₀,₉₇₅ с df = n − 1), но округление до 10 знаков, а не до 4:
    исход решается по неокруглённому интервалу (проверка кода, находка 4); 10 знаков снимают только шум плавающей точки при точном равенстве."""
    d = np.asarray(d, float); n = len(d); m = float(d.mean())
    if n < 2: return [round(m, 10), float("nan"), float("nan")]
    h = tq(p, n - 1) * float(d.std(ddof=1)) / np.sqrt(n)
    return [round(m, 10), round(m - h, 10), round(m + h, 10)]


def r4(x):
    """Для печати: числа — до 4 знаков, вложенные словари и списки — насквозь."""
    if isinstance(x, float): return round(x, 4)
    if isinstance(x, dict): return {k: r4(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [r4(v) for v in x]
    return x

GROWV = [("grow0", 0.), ("grow50", .5), ("grow75", .75), ("grow90", .9), ("grow95", .95), ("grow100", 1.)]
ARMS = [a for a, _ in GROWV] + ["growr100", "see100", "cells", "cellscut", "talk", "cut", "scratch", "scratchcells"]
PRESERVE = ["grow100", "grow95", "grow90", "grow75", "grow50", "grow0", "see100", "cells", "cellscut", "talk", "cut"]
SEEDS = list(range(12)); ALL8 = list(range(8))
TYPES = {"последняя цифра": [0, 1, 2], "часть цифр": [3, 7], "все цифры": [5, 6], "mod 9": [4]}
PARTNER = {"партнёр силён": [0, 1, 2, 3, 5], "партнёр слаб": [6, 7]}
FINAL, EARLY = 300000, 30000
STEPS1, REPS = 100000, 16  # детство и маски проверки при 0 < v < 1 — как в PREREG (сухой прогон: --steps1)
NEW8 = ["(a+b) mod 10", "(a·b) mod 10", "(a−b) mod 10", "a > b", "a ≡ b (mod 9)", "число переносов в a+b, до 9",
        "строка на столбец: Σ aₜ·bₜ mod 10", "2×2: (A·B)[0][0] mod 10"]  # NAMES в kid/social.py: индексы TYPES и PARTNER — по этому порядку


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f))
            if "child_sha" in d and d["seed"] in SEEDS:  # второй файл той же ветви и сида — в замок (порядок папок не выбирает прогон)
                old = runs.setdefault(d["arm"], {}).get(d["seed"])
                if old is not None: d["_dup"] = old.get("_dup", []) + [old["_file"]]
                d["_file"] = f; runs[d["arm"]][d["seed"]] = d
    return runs


def point(d, step=None):
    if step is None: return d["curve"][-1]
    return next((c for c in d["curve"] if c["step"] == step), None)


def val(d, key="new_in", step=None, tasks=ALL8):
    """Среднее по задачам tasks в точке; особые ключи: forget — старые 1–7 в конце детства минус в точке; auc — среднее new_in по точкам > 0."""
    if key == "forget": return float(np.mean(d["child"][-1]["old_in"]) - np.mean(point(d, step)["old_in"]))
    if key == "auc": return float(np.mean([np.mean([c["new_in"][j] for j in tasks]) for c in d["curve"] if c["step"] > 0]))
    p = point(d, step)
    if p is None or key not in p: return None
    return float(np.mean([p[key][j] for j in tasks]))


def full(runs, arms): return all(set(SEEDS) <= set(runs.get(a, {})) for a in arms)
def child_end(runs): return [float(np.mean(runs["grow100"][s]["child"][-1]["old_in"])) for s in SEEDS]  # S3: старые 1–7 в конце детства, по сидам
def mean(runs, arm, key="new_in", step=None, tasks=ALL8): return float(np.mean([val(runs[arm][s], key, step, tasks) for s in SEEDS]))


def diff(runs, x, y, key="new_in", step=None, tasks=ALL8, key_y=None):
    """x − y по сидам 0–11: [среднее, нижняя, верхняя] парного t; None, если нет всех сидов или точки."""
    if not full(runs, [x, y]): return None
    d = [(val(runs[x][s], key, step, tasks), val(runs[y][s], key_y or key, step, tasks)) for s in SEEDS]
    if any(p is None or q is None for p, q in d): return None
    return paired_t([p - q for p, q in d])


def decide(ci, rel, thr=0.):
    """Исход из трёх значений по интервалу: rel ">" или ">=" — предсказано выше порога, "<" — ниже."""
    if ci is None: return None
    m, lo, hi = ci
    if rel in (">", ">="): return 1 if (lo > thr if rel == ">" else lo >= thr) else 0 if hi < thr else None
    return 1 if hi < thr else 0 if lo > thr else None


def crossover(g, c):
    vs = sorted(g); d = {v: g[v] - c for v in vs}
    if d[vs[-1]] < 0: return "выше 1"
    for lo, hi in zip(vs[-2::-1], vs[::-1]):
        if d[lo] < 0: return round(lo + (hi - lo) * (-d[lo]) / (d[hi] - d[lo]), 10)
    return "ниже 0"


def num(x): return 1. if x == "выше 1" else 0. if x == "ниже 0" else x
def cens(x): return np.inf if x == "выше 1" else -np.inf if x == "ниже 0" else x
def uncens(x): return "выше 1" if x == np.inf else "ниже 0" if x == -np.inf else x


def window3(iv, lo, hi):
    """Исход V из трёх значений по интервалу v* [q1, q2] (цензура ±∞): 1 — lo < q1 и q2 ≤ hi; 0 — q2 ≤ lo или q1 > hi; иначе None."""
    if iv is None: return None
    q1, q2 = cens(iv[0]), cens(iv[1])
    return 1 if lo < q1 and q2 <= hi else 0 if q2 <= lo or q1 > hi else None


def share3(g):
    """V2 по парным повторам: g — исходы gt по повторам; 1 — доля единиц ≥ 0,975; 0 — доля нулей ≥ 0,975; иначе None."""
    return 1 if g.count(1) >= .975 * len(g) else 0 if g.count(0) >= .975 * len(g) else None


def gt(a, b):
    """a > b для двух точек перехода: обе «выше 1» или обе «ниже 0» — не определено (None); иначе «выше 1» — как 1, «ниже 0» — как 0."""
    if isinstance(a, str) and a == b: return None
    return int(num(a) > num(b))


def cross_stats(runs, partner, tasks=ALL8, pkey="new_in", B=2000, shift=None, keep=False):
    """v* по средним кривым роста (new_in) против партнёра (pkey); shift — {v: поправка к росту} (нулевая модель по потолку);
    keep — вернуть и повторы бутстрепа («_повторы»: выборки сидов одинаковы у всех вызовов — поток 0, B повторов)."""
    arms = [a for a, _ in GROWV]
    if not full(runs, arms + [partner]): return None
    def curve(ss): return {v: float(np.mean([val(runs[a][s], "new_in", None, tasks) for s in ss])) + (shift(v, ss) if shift else 0.) for a, v in GROWV}
    def part(ss): return float(np.mean([val(runs[partner][s], pkey, None, tasks) for s in ss]))
    v0 = crossover(curve(SEEDS), part(SEEDS)); r = np.random.default_rng(0); vals = []
    for _ in range(B):
        ss = list(r.choice(SEEDS, len(SEEDS))); vals.append(crossover(curve(ss), part(ss)))
    ext = sorted(cens(x) for x in vals)
    out = {"v*": v0, "интервал 95 % (цензура ±∞)": [uncens(ext[int(.025 * B)]), uncens(ext[int(np.ceil(.975 * B)) - 1])],
           "бутстреп 2,5–50–97,5 %": [round(float(np.percentile([num(x) for x in vals], q)), 4) for q in (2.5, 50, 97.5)],
           "доля «выше 1»": round(vals.count("выше 1") / B, 4), "доля «ниже 0»": round(vals.count("ниже 0") / B, 4)}
    if keep: out["_повторы"] = vals
    return out


def guess_in():
    import social_read
    return [float(x) for x in social_read.base_rates()["in"]]


def speed(d, guess, frac=.9):
    """Шаг, на котором прирост над угадыванием (длины 1–7) впервые достиг frac от итогового; None, если итог не выше угадывания (как в kid/levels_read.py)."""
    fin = np.mean(d["curve"][-1]["new_in"]) - guess
    if fin <= 0: return None
    return next(c["step"] for c in d["curve"] if np.mean(c["new_in"]) - guess >= frac * fin)


def table(runs, guess):
    out = {}
    for a in ARMS:
        r = {s: d for s, d in runs.get(a, {}).items() if s in SEEDS}
        if not r: continue
        ss = sorted(r); d0 = r[ss[0]]; row = {"n": len(r), "v": d0["v"], "params": d0["params"], "steps1": d0["steps1"], "steps2": d0["steps2"], "reps": d0.get("reps")}
        for k in ("new_in", "new_ood", "old_in", "old_ood", "new_in_A", "new_in_B", "new_in_mute", "new_in_cut", "new_in_joint", "new_ood_cut", "new_ood_mute", "new_ood_joint"):
            if k in d0["curve"][-1]: row[k] = round(float(np.mean([val(r[s], k) for s in ss])), 4)
        for name, ts in {**TYPES, **PARTNER}.items(): row[name] = round(float(np.mean([val(r[s], "new_in", None, ts) for s in ss])), 4)
        e = [val(r[s], "new_in", EARLY) for s in ss]; row["new_in_early"] = round(float(np.mean(e)), 4) if all(x is not None for x in e) else None
        row["auc"] = round(float(np.mean([val(r[s], "auc") for s in ss])), 4)
        if d0["child"]: row["child_old_in"] = round(float(np.mean([np.mean(r[s]["child"][-1]["old_in"]) for s in ss])), 4); row["forget"] = round(float(np.mean([val(r[s], "forget") for s in ss])), 4)
        sp = [speed(r[s], float(np.mean(guess))) for s in ss]; sp = [x for x in sp if x is not None]; row["speed90"] = int(np.median(sp)) if sp else None
        row["by_task_new_in"] = [round(float(v), 4) for v in np.mean([r[s]["curve"][-1]["new_in"] for s in ss], 0)]
        out[a] = row
    return out


def checks(runs):
    """Детство одно у ветвей сида; сохранение функции при сборке (preserve: |ΔP| < 1e-4, смен ответа нет); шаги; процессоры."""
    sha = {}; bad_sha = []
    for a, r in runs.items():
        for s, d in r.items():
            if d["child_sha"] is None: continue
            if s in sha and sha[s] != d["child_sha"]: bad_sha.append((a, s))
            sha.setdefault(s, d["child_sha"])
    pres = [(a, s, d["preserve"]) for a in PRESERVE for s, d in runs.get(a, {}).items() if not (d.get("preserve") and d["preserve"]["maxdp"] < 1e-4 and d["preserve"]["flips"] == 0)]
    steps = sorted({(d["steps1"], d["steps2"], d["curve"][-1]["step"]) for r in runs.values() for d in r.values()})
    dups = [(a, s, d["_dup"] + [d["_file"]]) for a, r in runs.items() for s, d in r.items() if d.get("_dup")]
    owner = {}
    for a, r in runs.items():
        for s, d in r.items():
            if d["child_sha"] is not None: owner.setdefault(d["child_sha"], set()).add(s)
    shared = sorted(sorted(v) for v in owner.values() if len(v) > 1)
    gv = dict(GROWV)
    chain = sorted((a, s) for a, r in runs.items() for s, d in r.items()
                   if d["steps2"] != FINAL or (d["child_sha"] is not None and d["steps1"] != STEPS1) or d.get("new") != NEW8
                   or (a in gv and (d["v"] != gv[a] or d.get("reps") != (REPS if 0 < gv[a] < 1 else 1))))
    cpus = sorted({str(d.get("cpu")) for r in runs.values() for d in r.values()})
    return {"детство расходится (ветвь, сид)": bad_sha, "функция A не сохранилась (ветвь, сид, preserve)": pres, "шаги (детство, уроки, последняя точка)": steps,
            "процессоры": cpus, "сидов по ветвям": {a: sorted(r) for a, r in runs.items()},
            "два файла ветви и сида": dups, "одно детство у разных сидов": shared, "цепочка не как в PREREG (ветвь, сид)": chain}


def ceil_of(ceil, v, tasks=ALL8):
    return float(np.mean([ceil["ceiling"][str(v)]["task"][j] for j in tasks]))


def full_vis(runs, arm, ref="grow100"):
    """Рост при 0 < v < 1 на примерах, где видны все цифры b (по всем маскам) против grow100 на тех же задачах и длинах с теми же весами;
    по сидам: [среднее, нижняя, верхняя] парного t разности, и обе точности."""
    if not full(runs, [arm, ref]) or "new_len_full" not in runs[arm][SEEDS[0]]["curve"][-1]: return None
    xs, ys = [], []
    for s in SEEDS:
        F = runs[arm][s]["curve"][-1]["new_len_full"]; L = runs[ref][s]["curve"][-1]["new_len"]
        n = sum(F[j][t][1] for j in ALL8 for t in range(7)); xs.append(sum(F[j][t][0] for j in ALL8 for t in range(7)) / n)
        ys.append(sum(F[j][t][1] * L[j][t] for j in ALL8 for t in range(7)) / n)
    return {"на полной видимости": round(float(np.mean(xs)), 4), f"{ref} на тех же примерах": round(float(np.mean(ys)), 4), "разность": paired_t(np.array(xs) - np.array(ys))}


def gates(runs):
    """Замки: проверки, их непустые пункты (почему замок) и «последняя точка у всех прогонов — шаг FINAL»."""
    c = checks(runs)
    why = {k: c[k] for k in ("детство расходится (ветвь, сид)", "два файла ветви и сида", "одно детство у разных сидов", "цепочка не как в PREREG (ветвь, сид)") if c[k]}
    final_ok = all(d["curve"][-1]["step"] == FINAL for r in runs.values() for d in r.values())
    return c, why, final_ok


def calib_ok(runs, ceil=None):
    """Исходы идут в калибровку, только если замков нет, последняя точка — FINAL и у всех 14 ветвей все сиды (проверка кода, находка 10);
    иначе прогон повторяется (под новыми именами заданий). Сухой прогон (--seeds) и сводка без потолка (N1 не решается, в калибровке
    стал бы 0) — тоже нет (второй раунд проверки, находки 1–2). Посылки ожиданий (находка 3): сборка сохранила функцию A у всех 11 ветвей
    (как S2) и детство выучено (как S3: среднее по сидам ≥ 0,8) — иначе нет; S1 и S4 — сами исходы на тех же данных, на калибровку не влияют."""
    c, why, final_ok = gates(runs)
    return not why and final_ok and full(runs, ARMS) and SEEDS == list(range(12)) and ceil is not None and not c["функция A не сохранилась (ветвь, сид, preserve)"] and float(np.mean(child_end(runs))) >= .8


def expectations(runs, ceil=None):
    """Ожидания записаны в docs/2026-12-15_kid_partner.md до запуска. Исход: 1, 0 или None."""
    E = {}; c, why, final_ok = gates(runs)
    lock = bool(why)
    def put(name, outcome, **kw): E[name] = {"исход": None if lock or not final_ok else outcome, **kw}
    def sign(name, x, y, rel, thr=0., key="new_in", step=None):
        ci = diff(runs, x, y, key, step); put(name, decide(ci, rel, thr), **{f"{x} − {y}" + (f", шаг {step}" if step else "") + (f", {key}" if key != "new_in" else ""): ci})
    # проверки исправности (не в калибровку)
    sign("S1", "grow0", "cells", "<")
    E["S1"]["вид"] = "проверка исправности"
    have = full(runs, PRESERVE); put("S2", int(not c["функция A не сохранилась (ветвь, сид, preserve)"]) if have else None, вид="проверка исправности",
                                     нарушения=c["функция A не сохранилась (ветвь, сид, preserve)"])
    if full(runs, ["grow100"]):
        ch = child_end(runs)
        put("S3", int(np.mean(ch) >= .8), вид="проверка исправности", **{"детство: старые 1–7 в конце, среднее по сидам": round(float(np.mean(ch)), 4), "наименьший сид": round(min(ch), 4)})
    else: put("S3", None, вид="проверка исправности")
    # точка перехода: исход по интервалу бутстрепа (V1, V3) и по парным повторам (V2); по точке — описательно
    X = cross_stats(runs, "cells"); put("V1", None if X is None else window3(X["интервал 95 % (цензура ±∞)"], .9, 1.), **{"v* против cells (8 задач)": X},
                                        **{"по точке (описательно)": None if X is None else int(isinstance(X["v*"], float) and .9 < X["v*"] <= 1)})
    xs, xw = cross_stats(runs, "cells", PARTNER["партнёр силён"], keep=True), cross_stats(runs, "cells", PARTNER["партнёр слаб"], keep=True)
    rs, rw = (xs.pop("_повторы") if xs else None), (xw.pop("_повторы") if xw else None)
    g2 = None if rs is None or rw is None else [gt(a, b) for a, b in zip(rs, rw, strict=True)]  # парность: те же выборки сидов, длины равны
    put("V2", None if g2 is None else share3(g2), **{"v*, партнёр силён": xs, "v*, партнёр слаб": xw},
        **({} if g2 is None else {"доля повторов: сильные выше": round(g2.count(1) / len(g2), 4), "не выше": round(g2.count(0) / len(g2), 4),
                                  "по точке (описательно)": gt(xs["v*"], xw["v*"])}))
    Y = cross_stats(runs, "talk"); put("V3", None if Y is None else window3(Y["интервал 95 % (цензура ±∞)"], .5, .75), **{"v* против talk (8 задач)": Y},
                                       **{"по точке (описательно)": None if Y is None else int(isinstance(Y["v*"], float) and .5 < Y["v*"] <= .75)})
    # сравнения ветвей
    sign("C1", "grow100", "cells", ">"); sign("C2", "cells", "talk", ">"); sign("C3", "cells", "cellscut", ">=", .2); sign("C4", "talk", "cut", ">=", .1)
    sign("G1", "grow100", "growr100", ">"); sign("G2", "grow100", "growr100", ">", step=EARLY); sign("G3", "grow100", "scratch", ">")
    sign("G4", "grow100", "scratch", ">", step=EARLY); sign("G5", "grow100", "see100", ">"); sign("G6", "cells", "scratchcells", ">")
    sign("G7", "cells", "scratchcells", ">", step=EARLY)
    # S4 — бывшее F1: после пилота (сид 12: забывание grow100 0,76) — проверка исправности, не в калибровку
    if full(runs, ["grow100"]): f = paired_t([val(runs["grow100"][s], "forget") for s in SEEDS]); put("S4", decide(f, ">=", .1), вид="проверка исправности", **{"забывание grow100 (старые 1–7: конец детства − конец уроков)": f})
    else: put("S4", None, вид="проверка исправности")
    sign("F2", "cells", "grow100", ">", key="old_in")
    if ceil is not None and full(runs, ["grow75", "grow100"]):
        g = paired_t([(ceil_of(ceil, .75) - val(runs["grow75"][s])) - (1 - val(runs["grow100"][s])) for s in SEEDS])
        put("N1", decide(g, ">"), **{"(потолок 0,75 − grow75) − (1 − grow100)": g, "потолок при 0,75": round(ceil_of(ceil, .75), 4)})
    else: put("N1", None, почему="нет потолка или сидов")
    if lock: E["замок"] = {"почему": "детство у сида, файлы или цепочка не как в PREREG — все исходы None", "где": why}
    if not final_ok: E["шаги"] = {"почему": f"последняя точка не {FINAL} — все исходы None"}
    return E


def main(argv):
    global FINAL, EARLY, SEEDS, STEPS1
    opts = {}
    for k in ("--json", "--ceiling", "--final", "--early", "--seeds", "--steps1"):
        if k in argv: i = argv.index(k); opts[k] = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    FINAL = int(opts.get("--final", FINAL)); EARLY = int(opts.get("--early", EARLY)); STEPS1 = int(opts.get("--steps1", STEPS1))
    if "--seeds" not in opts and (FINAL, EARLY, STEPS1) != (300000, 30000, 100000): sys.exit("сиды 0–11: шаги только как в PREREG (300 000, 30 000, детство 100 000)")
    if "--seeds" in opts: SEEDS = [int(x) for x in opts["--seeds"].split(",")]; print("сиды не 0–11 — только сухой прогон цепочки:", SEEDS)
    ceil = json.load(open(opts["--ceiling"])) if "--ceiling" in opts else None
    runs = load(argv); guess = guess_in(); T = table(runs, guess); C = checks(runs); E = expectations(runs, ceil)
    X = {p: cross_stats(runs, p) for p in ("cells", "talk", "cellscut", "cut", "scratchcells")}
    for name, k in (("talk, общий ответ пары", "new_in_joint"), ("talk, ответ A", "new_in_A")):
        X[name] = cross_stats(runs, "talk", pkey=k) if full(runs, ["talk"]) and k in runs["talk"][SEEDS[0]]["curve"][-1] else None
    XG = {f"{g} против {p}": cross_stats(runs, p, ts) for g, ts in {**TYPES, **PARTNER}.items() for p in ("cells", "talk")}
    XT = {}
    for p in ("cells", "talk"):
        if full(runs, [a for a, _ in GROWV] + [p]):
            for j in ALL8:
                above = mean(runs, p, tasks=[j]) - guess[j] >= .05
                XT[f"{next(iter(runs[p].values()))['new'][j]} против {p}"] = cross_stats(runs, p, [j], B=500)["v*"] if above else "партнёр на уровне угадывания"
    FV = {a: full_vis(runs, a) for a, v in GROWV if 0 < v < 1}
    CE = None
    if ceil is not None:
        CE = {"потолок по v (8 задач)": {v: round(ceil_of(ceil, v), 4) for v in ceil["v"]},
              "потолок по типам": {g: {v: round(ceil_of(ceil, v, ts), 4) for v in ceil["v"]} for g, ts in {**TYPES, **PARTNER}.items()}}
        if full(runs, [a for a, _ in GROWV]):
            CE["доля потолка у роста"] = {a: round(mean(runs, a) / ceil_of(ceil, v), 4) for a, v in GROWV}
            gap1 = lambda ss: float(np.mean([1 - val(runs["grow100"][s]) for s in ss]))
            CE["нулевая точка перехода против cells (рост теряет до потолка столько же, сколько при v = 1)"] = cross_stats(
                runs, "cells", shift=lambda v, ss: ceil_of(ceil, v) - gap1(ss) - float(np.mean([val(runs[dict((w, a) for a, w in GROWV)[v]][s]) for s in ss])))
    print(f"угадывание (длины 1–7, по задачам): " + " ".join(f"{g:.3f}" for g in guess))
    print("ветвь         n  v     парам   new_in  new_ood  ранние  auc     скор90   old_in  забыв.  | части")
    for a, r in T.items():
        parts = ", ".join(f"{k[7:]} {r[k]:.3f}" for k in ("new_in_A", "new_in_B", "new_in_mute", "new_in_cut", "new_in_joint") if k in r)
        print(f'{a:12s} {r["n"]:2d} {r["v"]:.2f} {r["params"]:6d}  {r["new_in"]:.4f}  {r["new_ood"]:.4f}  {r["new_in_early"] if r["new_in_early"] is not None else float("nan"):.4f}  {r["auc"]:.4f}  '
              f'{r["speed90"] or 0:6d}  {r["old_in"]:.4f}  ' + (f'{r["forget"]:+.4f}' if "forget" in r else "   —   ") + "  | " + parts)
        print("              по типам: " + ", ".join(f"{g} {r[g]:.3f}" for g in list(TYPES) + list(PARTNER)))
    print("проверки:", json.dumps({k: v for k, v in C.items() if k != "сидов по ветвям"}, ensure_ascii=False))
    print("точка перехода (8 задач):", json.dumps(r4(X), ensure_ascii=False))
    print("точка перехода по типам:", json.dumps(r4(XG), ensure_ascii=False))
    print("точка перехода по задачам:", json.dumps(r4(XT), ensure_ascii=False))
    print("рост на примерах с полной видимостью b:", json.dumps(r4(FV), ensure_ascii=False))
    if CE: print("потолок по информации:", json.dumps(r4(CE), ensure_ascii=False))
    for k, v in E.items(): print(k, json.dumps(r4(v), ensure_ascii=False))
    cal = [v["исход"] for k, v in E.items() if v.get("вид") != "проверка исправности" and "исход" in v]
    print(f"ожиданий для калибровки {len(cal)}: решено {sum(x is not None for x in cal)}, сбылось {sum(x == 1 for x in cal)}, не сбылось {sum(x == 0 for x in cal)}")
    CO = calib_ok(runs, ceil)
    print("в калибровку:", "да" if CO else "НЕТ — замок, не та последняя точка, неполные сиды, сухой прогон или нет потолка; исходы не вносить, прогон повторить")
    if "--json" in opts:
        json.dump({"table": T, "checks": C, "crossover": X, "crossover_types": XG, "crossover_tasks": XT, "full_vis": FV, "ceiling": CE, "expectations": E,
                   "final": FINAL, "early": EARLY, "guess": guess, "calib_ok": CO}, open(opts["--json"], "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушки с известным ответом: рост g(v) = 0,5 + 0,45·v, cells 0,9 → v* = 0,8889; talk 0,6 → v* = 0,2222; шум сидов ±0,01.
    Добавлено по проверке кода (мутанты проверяющего, docs/2026-12-15_kid_partner.md): заглушка строится из литералов PREREG, а не из констант
    модуля; константы — как в PREREG (задачи — по именам); границы decide и crossover; val, point, diff, ceil_of на ручных данных; preserve по
    каждой из 11 ветвей; бутстреп v* вторым способом; миры в памяти с разными задачами и с ранней точкой, не похожей на последнюю (world):
    все их исходы выведены из формул в комментариях."""
    import tempfile, inspect, shutil
    global FINAL, EARLY, SEEDS
    F0, E0 = FINAL, EARLY  # значения по умолчанию (их берёт main без --final и --early) — до сброса ниже
    FINAL, EARLY = 300000, 30000
    NEW8 = ["(a+b) mod 10", "(a·b) mod 10", "(a−b) mod 10", "a > b", "a ≡ b (mod 9)", "число переносов в a+b, до 9",
            "строка на столбец: Σ aₜ·bₜ mod 10", "2×2: (A·B)[0][0] mod 10"]  # NAMES в kid/social.py — порядок задач в json ("new")
    VGRID = {"grow0": 0., "grow50": .5, "grow75": .75, "grow90": .9, "grow95": .95, "grow100": 1.}  # сетка видимости из PREREG
    PRES11 = ["grow100", "grow95", "grow90", "grow75", "grow50", "grow0", "see100", "cells", "cellscut", "talk", "cut"]  # ветви S2 из PREREG
    r = np.random.default_rng(1); tmp = tempfile.mkdtemp()
    base = {"grow100": .95, "growr100": .93, "see100": .9, "cells": .9, "cellscut": .5, "talk": .6, "cut": .4, "scratch": .92, "scratchcells": .9, **{a: .5 + .45 * v for a, v in VGRID.items()}}
    for a, m in base.items():
        for s in range(13):
            e = r.normal(0, .01) + (.03 * (-1) ** s if a == "scratchcells" else 0.); child = [{"step": 100000, "train_acc": .9, "old_in": [.9] * 8, "old_ood": [.5] * 8}]
            curve = []
            for st in range(0, 300001, 10000):
                c = {"step": st, "new_in": [(m + e) * min(1, .2 + st / 150000)] * 8, "new_ood": [m / 2] * 8, "old_in": [.9] * 8 if st == 0 else [.7 if a.startswith("grow") else .8] * 8,
                     "old_ood": [.5] * 8 if st == 0 else [.4] * 8, "new_len": [[(m + e + .01 * (t - 3)) * min(1, .2 + st / 150000) for t in range(7)] for _ in range(8)]}
                if a in ("talk", "cut"): c["new_in_joint"] = [m + .05] * 8
                if a.startswith("grow") and 0 < VGRID.get(a, 1.) < 1: c["new_len_full"] = [[[5 * (t + 1), 10 * (t + 1)] for t in range(7)] for _ in range(8)]
                curve.append(c)
            d = {"arm": a, "seed": s, "v": VGRID.get(a, 1.), "steps1": 0 if a.startswith("scratch") else 100000, "steps2": 300000, "params": 42000,
                 "child_sha": None if a.startswith("scratch") else f"x{s}", "preserve": None if a.startswith("scratch") else {"maxdp": .1 if a == "growr100" else 0., "flips": 5 if a == "growr100" else 0},
                 "reps": 16 if 0 < VGRID.get(a, 1.) < 1 else 1, "cpu": "заглушка", "new": NEW8, "child": [] if a.startswith("scratch") else child, "curve": curve}
            json.dump(d, open(os.path.join(tmp, f"{a}_s{s}.json"), "w"))
    json.dump({"arm": "grow100", "seed": 3, "curve": []}, open(os.path.join(tmp, "zz_grow100_s3.json"), "w"))  # чужой json без отпечатка
    runs = load([tmp]); R0 = load([tmp]); good = True
    def chk(c, msg):
        nonlocal good; good &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + msg)
    chk((F0, E0) == (300000, 30000) and SEEDS == list(range(12)) and ALL8 == list(range(8)) and GROWV == list(VGRID.items()) and sorted(PRESERVE) == sorted(PRES11)
        and inspect.signature(cross_stats).parameters["B"].default == 2000
        and {g: [NEW8[j] for j in ts] for g, ts in PARTNER.items()} == {"партнёр силён": NEW8[:4] + [NEW8[5]], "партнёр слаб": NEW8[6:]}
        and {g: [NEW8[j] for j in ts] for g, ts in TYPES.items()} == {"последняя цифра": NEW8[:3], "часть цифр": [NEW8[3], NEW8[7]], "все цифры": NEW8[5:7], "mod 9": [NEW8[4]]},
        "константы — как в PREREG: шаги 300 000 и 30 000 по умолчанию, сиды 0–11, 8 задач, сетка v, 11 ветвей S2, B = 2000, группы задач по именам")
    chk(all(sorted(r_) == list(range(12)) for r_ in runs.values()) and runs["grow100"][3]["child_sha"] == "x3", "сид 12 (пилот) отброшен при загрузке; json без отпечатка не грузится")
    x = cross_stats(runs, "cells"); y = cross_stats(runs, "talk")
    chk(abs(x["v*"] - .8889) < .01 and abs(y["v*"] - .2222) < .02, f"точка перехода на заглушке: cells {x['v*']} (ждём 0,8889), talk {y['v*']} (ждём 0,2222)")
    chk(crossover({0: .5, .5: .6, 1: .7}, .8) == "выше 1" and crossover({0: .9, .5: .95, 1: .99}, .8) == "ниже 0" and crossover({0: .9, .5: .7, 1: .95}, .8) == .7,
        "крайние случаи: «выше 1», «ниже 0», немонотонная кривая — от v = 1 вниз")
    # равенство в v = 1 — не проигрыш: от 0,5 (−0,1) до 1 (0) → 1,0; равенство в 0,5 — не проигрыш и ниже нет проигрыша → «ниже 0»;
    # 0,9 (−0,013) и 0,95 (+0,027): 0,9 + 0,05·0,013/0,04 = 0,91625 — 4 знака
    chk(crossover({0: .5, .5: .7, 1: .8}, .8) == 1. and crossover({0: .9, .5: .8, 1: .9}, .8) == "ниже 0"
        and abs(crossover({0: .5, .5: .7, .75: .8, .9: .86, .95: .9, 1: .95}, .873) - .91625) < 1e-8, "crossover: равенство — не проигрыш; 10 знаков (0,91625, не 0,9162)")
    chk(num("выше 1") == 1. and num("ниже 0") == 0. and num(.37) == .37, "num: «выше 1» — 1, «ниже 0» — 0, число — как есть")
    chk(decide([.1, .05, .15], ">") == 1 and decide([.1, -.01, .2], ">") is None and decide([-.1, -.2, -.05], ">") == 0 and decide([.25, .21, .3], ">=", .2) == 1
        and decide([.25, .19, .3], ">=", .2) is None and decide([-.1, -.2, -.05], "<") == 1 and decide([.1, .05, .2], "<") == 0, "исход из трёх значений по интервалу")
    chk(decide([.1, 0., .2], ">") is None and decide([-.1, -.2, 0.], ">") is None and decide([.25, .2, .3], ">=", .2) == 1 and decide([.15, .1, .2], ">=", .2) is None
        and decide([0., -.1, .1], "<") is None and decide([-.1, -.2, 0.], "<") is None and decide([.1, 0., .2], "<") is None and decide(None, ">") is None
        and decide([.1, float("nan"), float("nan")], ">") is None, "decide на границе: «>» и «<» строго, «≥» нестрого; интервал через порог и NaN — None")
    import tstat
    rq = np.random.default_rng(5).normal(.03, .02, 12)
    chk(paired_t(rq) != tstat.paired_t(rq) and [round(q, 4) for q in paired_t(rq)] == tstat.paired_t(rq) and decide(paired_t([.19996] * 12), ">=", .2) == 0
        and decide(paired_t([.3 - .1] * 12), ">=", .2) == 1 and decide(paired_t([4e-5] * 12), ">") == 1 and decide(paired_t([1e-17] * 12), ">") is None,
        "paired_t сводки: та же формула, что в tstat, но решение по 10 знакам — 0,19996 не «≥ 0,2» (при 4 знаках было бы 1); 0,3 − 0,1 — «≥ 0,2»")
    chk(window3([.92, .98], .9, 1.) == 1 and window3([.95, 1.], .9, 1.) == 1 and window3([.9, .95], .9, 1.) is None and window3([.88, .95], .9, 1.) is None
        and window3([.85, .9], .9, 1.) == 0 and window3([.95, "выше 1"], .9, 1.) is None and window3(["выше 1", "выше 1"], .9, 1.) == 0
        and window3(["ниже 0", .5], .5, .75) == 0 and window3(["ниже 0", .6], .5, .75) is None and window3([.76, .9], .5, .75) == 0 and window3(None, .5, .75) is None,
        "window3: внутри окна (lo, hi] — 1, весь вне — 0, через границу — None; «выше 1» — +∞, «ниже 0» — −∞")
    chk(share3([1] * 975 + [0] * 25) == 1 and share3([1] * 974 + [0] * 26) is None and share3([0] * 975 + [None] * 25) == 0
        and share3([0] * 974 + [1] * 26) is None and share3([1] * 500 + [None] * 500) is None, "share3: доля ≥ 0,975 единиц — 1, нулей — 0, иначе None")
    # добавлено во втором раунде проверки (мутанты проверяющего): None — ни в единицы, ни в нули; цензура в обе стороны; край окна; печать; 6 знаков
    chk(share3([0] * 974 + [None] * 26) is None and share3([1] * 974 + [None] * 26) is None and share3([1] * 975 + [None] * 25) == 1,
        "share3: пара с одинаковой цензурой (None) не идёт ни в «выше», ни в «не выше»: 974 нуля и 26 None — None")
    chk(cens("выше 1") == np.inf and cens("ниже 0") == -np.inf and cens(.3) == .3 and uncens(np.inf) == "выше 1" and uncens(-np.inf) == "ниже 0" and uncens(.3) == .3
        and window3([1., "выше 1"], .9, 1.) is None and window3([.75, .8], .5, .75) is None,
        "cens и uncens: «выше 1» ↔ +∞, «ниже 0» ↔ −∞, число — как есть; window3: интервал от верхнего края окна вверх — None, не 0 (окно (lo; hi])")
    chk(r4({"a": [.123456, {"b": (.987654, "выше 1")}], "c": 3, "d": None}) == {"a": [.1235, {"b": [.9877, "выше 1"]}], "c": 3, "d": None},
        "r4 (печать): числа — 4 знака, словари и списки — насквозь, строки, целые и None — как есть")
    chk(decide(paired_t([.2 - 3e-7] * 12), ">=", .2) == 0, "paired_t: решение по 10 знакам — 0,2 − 3·10⁻⁷ не «≥ 0,2» (при 6 знаках было бы 1)")
    # val: последняя точка [0, 0, 0, 0, 0, 0,3, 0,9, 1] — среднее 0,275 (медиана 0), задачи 6–7 — 0,95; забывание 0,95 − 0,2 = 0,75 (не 0,5 − 0,2)
    dv = {"child": [{"step": 10000, "old_in": [.5] * 8}, {"step": 100000, "old_in": [.95] * 8}],
          "curve": [{"step": 0, "new_in": [0.] * 8, "old_in": [.95] * 8}, {"step": 30000, "new_in": [.1] * 8, "old_in": [.6] * 8},
                    {"step": 40000, "new_in": [.2] * 8, "old_in": [.5] * 8}, {"step": 290000, "new_in": [.3] * 8, "old_in": [.4] * 8},
                    {"step": 300000, "new_in": [0., 0., 0., 0., 0., .3, .9, 1.], "old_in": [.2] * 8}]}
    chk(abs(val(dv) - .275) < 1e-12 and abs(val(dv, tasks=[6, 7]) - .95) < 1e-12 and val(dv, step=30000) == .1 and val(dv, step=20000) is None
        and point(dv, 35000) is None and val(dv, "new_ood") is None and abs(val(dv, "forget") - .75) < 1e-12,
        "val: последняя точка, среднее по задачам, шаг — точно; нет точки или ключа — None; забывание — от последней точки детства")
    rd = {"x": {s: {"curve": [{"step": 30000, "new_in": [.5] * 8}, {"step": 300000, "new_in": [.6] * 8}]} for s in range(12)},
          "y": {s: {"curve": [{"step": 30000 if s != 3 else 40000, "new_in": [.4] * 8}, {"step": 300000, "new_in": [.5] * 8}]} for s in range(12)}}
    chk(diff(rd, "x", "y", step=30000) is None and diff(rd, "x", "y") == [.1, .1, .1] and diff(rd, "x", "z") is None, "diff: нет точки у сида или нет ветви — None")
    cg = {"ceiling": {"0.75": {"task": [.1 * j for j in range(8)]}, "0.9": {"task": [1.] * 8}}}
    chk(abs(ceil_of(cg, .75) - .35) < 1e-12 and abs(ceil_of(cg, .75, [6, 7]) - .65) < 1e-12 and ceil_of(cg, .9) == 1., "ceil_of: среднее по задачам, ключ str(v)")
    def viol(arm, pr):
        rr = {a: dict(r_) for a, r_ in R0.items()}; rr[arm][0] = {**R0[arm][0], "preserve": pr}
        return bool(checks(rr)["функция A не сохранилась (ветвь, сид, preserve)"])
    chk(all(viol(a, {"maxdp": 1e-3, "flips": 0}) and viol(a, {"maxdp": 0., "flips": 1}) and viol(a, None) and not viol(a, {"maxdp": 5e-5, "flips": 0}) for a in PRES11)
        and not any(viol(a, {"maxdp": .5, "flips": 9}) for a in ("growr100", "scratch", "scratchcells")),
        "preserve: |ΔP| ≥ 1e-4, смены ответа или нет записи у любой из 11 ветвей S2 — нарушение; growr100 и свежие сети не проверяются")
    def vstar(g, c):  # второй способ: кусочно-линейная g(v) − c, от v = 1 вниз; корень на отрезке — np.interp
        vs = sorted(g); dd = [g[v] - c for v in vs]
        if dd[-1] < 0: return "выше 1"
        for k in range(len(vs) - 1, 0, -1):
            if dd[k - 1] < 0: return float(np.interp(0., [dd[k - 1], dd[k]], [vs[k - 1], vs[k]]))
        return "ниже 0"
    mg = {v: np.array([np.mean(R0[a][s]["curve"][-1]["new_in"]) for s in range(12)]) for a, v in VGRID.items()}
    mc = np.array([np.mean(R0["cells"][s]["curve"][-1]["new_in"]) for s in range(12)]); rb = np.random.default_rng(0); vb = []
    for _ in range(400): ss = rb.choice(list(range(12)), 12); vb.append(vstar({v: float(m[ss].mean()) for v, m in mg.items()}, float(mc[ss].mean())))
    nb = [1. if q == "выше 1" else 0. if q == "ниже 0" else q for q in vb]; xb = cross_stats(R0, "cells", B=400); pb = xb["бутстреп 2,5–50–97,5 %"]
    chk(np.allclose(pb, np.percentile(nb, [2.5, 50, 97.5]), atol=2e-4) and pb[0] < xb["v*"] < pb[2] and xb["доля «выше 1»"] == round(vb.count("выше 1") / 400, 4)
        and xb["доля «ниже 0»"] == round(vb.count("ниже 0") / 400, 4) and xb["v*"] == round(vstar({v: float(m.mean()) for v, m in mg.items()}, float(mc.mean())), 10)
        and xb["интервал 95 % (цензура ±∞)"] == [uncens(sorted(cens(q if isinstance(q, str) else round(q, 10)) for q in vb)[k]) for k in (10, 389)],
        f"v* и бутстреп вторым способом (те же повторы сидов, поток 0, 400 повторов): {pb} против {[round(float(q), 4) for q in np.percentile(nb, [2.5, 50, 97.5])]}")
    ceil = {"v": [0., .5, .75, .9, .95, 1.], "ceiling": {str(v): {"task": [.4 + .6 * v] * 8} for v in (0., .5, .75, .9, .95, 1.)}}
    E = expectations(runs, ceil)
    want = {"S1": 1, "S2": 1, "S3": 1, "V1": 0, "V2": 0, "V3": 0, "C1": 1, "C2": 1, "C3": 1, "C4": 1, "G1": 1, "G2": 1, "G3": 1, "G4": 1, "G5": 1,
            "G6": None, "G7": None, "S4": 1, "F2": 1, "N1": 0}
    got = {k: v.get("исход", k) for k, v in E.items()}
    chk(got == want, "ожидания на заглушке: " + " ".join(f"{k}={v}" for k, v in got.items()))
    chk({k for k, v in E.items() if v.get("вид") == "проверка исправности"} == {"S1", "S2", "S3", "S4"}, "проверки исправности — ровно S1–S4 (вне калибровки)")
    fv = full_vis(runs, "grow50"); g100 = float(np.mean([runs["grow100"][s]["curve"][-1]["new_in"][0] for s in range(12)])) + .01
    chk(fv is not None and fv["на полной видимости"] == .5 and abs(fv["grow100 на тех же примерах"] - g100) < 1e-4,
        f"полная видимость на заглушке: {fv['на полной видимости'] if fv else None} (ждём 0,5), grow100 с весами примеров {fv['grow100 на тех же примерах'] if fv else None} (ждём {g100:.4f}, без весов было бы на 0,01 меньше)")
    ceil2 = {"v": ceil["v"], "ceiling": {k: {"task": [q + .1 for q in c["task"]]} for k, c in ceil["ceiling"].items()}}
    chk(expectations(runs, ceil2)["N1"]["исход"] == 1, "N1 на втором потолке (0,95 при v = 0,75): (0,95 − 0,8375) − 0,05 > 0 — исход 1")
    # --- миры в памяти: 8 задач разные, ранняя точка 30 000 не похожа на последнюю, прочие точки — 0,5 у всех ветвей ---
    def world(fin, early=None, old_end=None, child_end=.81, eps=True, drop=(), cut_last=(), noisy=("cells",), dl=.006):
        """fin[ветвь] — 8 точностей new_in в точке 300 000, одинаковы у сидов; у ветвей noisy (по умолчанию cells) при eps — сдвиг сида +dl (сид 0)
        и −dl/11 (прочие), в среднем 0; early[ветвь] — в точке 30 000 (иначе fin − 0,3). Детство — 10 точек: первая 0,5, прочие child_end;
        old_in в конце — old_end."""
        W = {}
        for a, f in fin.items():
            e = (early or {}).get(a, [q - .3 for q in f]); scr = a.startswith("scratch")
            for s in range(12):
                sh = (dl if s == 0 else -dl / 11) if eps and a in noisy else 0.
                cv = [{"step": st, "new_in": [q + sh for q in (f if st == 300000 else e if st == 30000 else [.5] * 8)], "new_ood": [.2] * 8, "old_ood": [.3] * 8,
                       "old_in": [child_end] * 8 if st == 0 else [(old_end or {}).get(a, .7)] * 8 if st == 300000 else [.5] * 8} for st in range(0, 300001, 10000)]
                W.setdefault(a, {})[s] = {"arm": a, "seed": s, "v": VGRID.get(a, 1.), "steps1": 0 if scr else 100000, "steps2": 300000, "child_sha": None if scr else f"w{s}", "reps": 16 if 0 < VGRID.get(a, 1.) < 1 else 1,
                                          "preserve": None if scr else {"maxdp": .5 if a == "growr100" else 0., "flips": 9 if a == "growr100" else 0}, "new": NEW8,
                                          "child": [] if scr else [{"step": 10000 * (k + 1), "old_in": [.5 if k == 0 else child_end] * 8} for k in range(10)],
                                          "curve": cv[:-1] if (a, s) in cut_last else cv}
        for a, s in drop: del W[a][s]
        return W
    # рост: сильные задачи 0–3, 5 — 0,9 + 0,08·v; mod 9 — 0,91; слабые 6, 7 — 0,566 + 0,1·v. Среднее по 8: G(v) = (6,542 + 0,6·v)/8.
    gv = lambda v: [.9 + .08 * v] * 4 + [.91, .9 + .08 * v, .566 + .1 * v, .566 + .1 * v]; G = lambda v: (6.542 + .6 * v) / 8
    def arms(cw, talk, cut_gap, cs_gap):
        """cells: 0,99 на сильных, 0,91 на mod 9, cw на слабых; talk — одно число на всех задачах; cut = talk − cut_gap; cellscut = cells − cs_gap;
        в конце growr100 = grow100 + 0,01, scratch = grow100 − 0,02, see100 = grow100 − 0,01, scratchcells = cells − 0,01;
        на шаге 30 000 знаки growr100, scratch и scratchcells обратные (−0,01, +0,02, +0,01)."""
        c = [.99] * 4 + [.91, .99, cw, cw]; g1 = gv(1.); g1e = [q - .3 for q in g1]
        fin = {a: gv(v) for a, v in VGRID.items()}
        fin.update(cells=c, cellscut=[q - cs_gap for q in c], talk=[talk] * 8, cut=[talk - cut_gap] * 8, growr100=[q + .01 for q in g1],
                   scratch=[q - .02 for q in g1], see100=[q - .01 for q in g1], scratchcells=[q - .01 for q in c])
        return fin, {"growr100": [q - .01 for q in g1e], "scratch": [q + .02 for q in g1e], "scratchcells": [q + .01 - .3 for q in c]}
    # мир A: cells по 8 задачам 7,1/8 = 0,8875 → v* = (7,1 − 6,542)/0,6 = 0,93; сильные: 0,98 < 0,99 при v = 1 → «выше 1»; слабые: (0,62 − 0,566)/0,1 = 0,54;
    # talk = G(0,72) → v* 0,72; C3 0,25, C4 0,12, S3 0,81, S4 0,81 − 0,69 = 0,12 (у grow50 0,02), F2 0,75 − 0,69; N1 0,983 − G(0,75) − (1 − G(1)) = +0,00175
    # (с grow95 вместо grow100 было бы −0,002); C1 G(1) − 0,8875 = +0,00525; G1 −0,01, G2 +0,01, G3 +0,02, G4 −0,02, G5 +0,01, G6 +0,01, G7 −0,01.
    WA = world(*arms(.62, G(.72), .12, .25), old_end={"cells": .75, "grow100": .69, "grow50": .79}, child_end=.81)
    xa = {g: cross_stats(WA, "cells", ts, B=20)["v*"] for g, ts in (("8", list(range(8))), ("сильные", [0, 1, 2, 3, 5]), ("слабые", [6, 7]))}
    chk(xa == {"8": .93, "сильные": "выше 1", "слабые": .54} and cross_stats(WA, "talk", B=20)["v*"] == .72
        and cross_stats(world(*arms(.62, G(.72), .12, .25), drop=[("grow50", 2)]), "cells", B=5) is None,
        f"v* на мире с разными задачами (из формул): 8 задач 0,93, сильные «выше 1», слабые 0,54, talk 0,72 — {xa}; нет сида у grow50 — None")
    EA = expectations(WA, {"ceiling": {"0.75": {"task": [.983] * 8}}}); gA = {k: v.get("исход", k) for k, v in EA.items()}
    chk(gA == dict(S1=1, S2=1, S3=1, V1=1, V2=1, V3=1, C1=1, C2=1, C3=1, C4=1, G1=0, G2=1, G3=1, G4=0, G5=1, G6=1, G7=0, S4=1, F2=1, N1=1),
        "мир A (пороги с запасом сверху, ранняя точка против последней): " + " ".join(f"{k}={v}" for k, v in gA.items()))
    # мир B: cells на слабых 0,65 → по 8 задачам 7,16/8 = 0,895 > G(1) = 0,89275 → V1 «выше 1» (0), C1 −0,00225 (0); слабые (0,65 − 0,566)/0,1 = 0,84 → V2 1;
    # talk = G(0,52) → V3 1; C3 0,15, C4 0,07, S3 0,79, S4 0,79 − 0,72 = 0,07 — все 0; у see100 нет сида 1 → S2 и G5 None; потолка нет → N1 None
    EB = expectations(world(*arms(.65, G(.52), .07, .15), old_end={"cells": .75, "grow100": .72, "grow50": .79}, child_end=.79, drop=[("see100", 1)]))
    gB = {k: v.get("исход", k) for k, v in EB.items()}
    chk(gB == dict(S1=1, S2=None, S3=0, V1=0, V2=1, V3=1, C1=0, C2=1, C3=0, C4=0, G1=0, G2=1, G3=1, G4=0, G5=None, G6=1, G7=0, S4=0, F2=1, N1=None)
        and EB["V1"]["v* против cells (8 задач)"]["доля «выше 1»"] == 1., "мир B (пороги с запасом снизу, «выше 1», нет сида у see100): " + " ".join(f"{k}={v}" for k, v in gB.items()))
    chk(EB["V1"]["v* против cells (8 задач)"]["интервал 95 % (цензура ±∞)"] == ["выше 1", "выше 1"] and EB["V1"]["по точке (описательно)"] == 0,
        "мир B: интервал v* — [«выше 1», «выше 1»] (метки, не числа); по точке «выше 1» — вне окна (0)")
    # мир C: без сдвига сидов; talk = G(0,78) → V3 0; C3 ровно 0,2 и C4 ровно 0,1 — «≥» выполняется (1)
    EC = expectations(world(*arms(.62, G(.78), .1, .2), old_end={"cells": .75, "grow100": .69, "grow50": .79}, child_end=.81, eps=False))
    gC = {k: v.get("исход", k) for k, v in EC.items()}
    chk(gC == dict(S1=1, S2=1, S3=1, V1=1, V2=1, V3=0, C1=1, C2=1, C3=1, C4=1, G1=0, G2=1, G3=1, G4=0, G5=1, G6=1, G7=0, S4=1, F2=1, N1=None),
        "мир C (v* talk 0,78; C3 и C4 ровно на пороге): " + " ".join(f"{k}={v}" for k, v in gC.items()))
    # мир E (исходы V по интервалу бутстрепа, а не по точке): у cells и talk шум сидов dl = 0,04 (сид 0 +0,04, прочие −0,04/11); в повторе с k копиями
    # сида 0 сдвиг среднего 0,04·(k − 1)/11; k = 0 — доля (11/12)¹² = 0,35, k ≥ 3 — 0,07. cells: 0,975 на сильных, 0,6595 на слабых, по 8 задачам 0,888.
    # V1: v* = (8·(0,888 + сдвиг) − 6,542)/0,6 = 0,9367 + 13,3·сдвиг: k = 0 — 0,888 < 0,9, k = 3 — «выше 1» → интервал через обе границы — None; по точке 0,9367 — 1.
    # V3: talk = G(0,72) + сдвиг → v* = 0,72 + сдвиг/0,075: k = 0 — 0,6715, k = 3 — 0,817 > 0,75 → None; по точке 0,72 — 1.
    # V2: сильные v* = 0,9375 + сдвиг/0,08, слабые 0,935 + сдвиг/0,1 → разность 0,0025 + 2,5·сдвиг: k = 0 — −0,0066 («не выше», 0,35 повторов),
    # k = 1, 2 — «выше» (0,58), k ≥ 3 — обе или сильные «выше 1» (на слабых 0,6595 + 0,0073 > 0,666 у роста) → None; по точке +0,0025 — 1.
    fE, eE = arms(.62, G(.72), .12, .25); fE["cells"] = [.975] * 4 + [.91, .975, .6595, .6595]
    WE = world(fE, eE, old_end={"cells": .75, "grow100": .69, "grow50": .79}, noisy=("cells", "talk"), dl=.04); EE = expectations(WE)
    chk(all(EE[k]["исход"] is None and EE[k]["по точке (описательно)"] == 1 for k in ("V1", "V2", "V3")) and 0 < EE["V2"]["не выше"] < .975 and 0 < EE["V2"]["доля повторов: сильные выше"] < .975,
        "мир E: точка в окне, интервал бутстрепа через границу — V1, V2, V3 None, по точке 1: " + " ".join(f"{k}={EE[k]['исход']}/{EE[k]['по точке (описательно)']}" for k in ("V1", "V2", "V3"))
        + f"; V2: доля «выше» {EE['V2']['доля повторов: сильные выше']}, «не выше» {EE['V2']['не выше']}")
    def shares2(W, B=2000):
        """Доли V2 вторым способом: те же выборки сидов (поток 0, B повторов), v* сильных и слабых в одном повторе — vstar; одинаковая цензура
        у обоих — ни «выше», ни «не выше»; иначе «выше 1» как 1, «ниже 0» как 0 (как в gt)."""
        def per(a, ts): return np.array([np.mean([W[a][s]["curve"][-1]["new_in"][j] for j in ts]) for s in range(12)])
        gs = [({v: per(a, ts) for a, v in VGRID.items()}, per("cells", ts)) for ts in ([0, 1, 2, 3, 5], [6, 7])]
        rb = np.random.default_rng(0); one = zero = 0; lab = {"выше 1": 1., "ниже 0": 0.}
        for _ in range(B):
            ss = rb.choice(list(range(12)), 12); a_, b_ = (vstar({v: float(m[ss].mean()) for v, m in g.items()}, float(c[ss].mean())) for g, c in gs)
            if isinstance(a_, str) and a_ == b_: continue
            x, y = (lab[q] if isinstance(q, str) else q for q in (a_, b_)); one += x > y; zero += not x > y
        return round(one / B, 4), round(zero / B, 4)
    chk((EE["V2"]["доля повторов: сильные выше"], EE["V2"]["не выше"]) == shares2(WE) and all("_повторы" not in EE[k][q] for k, q in
        (("V1", "v* против cells (8 задач)"), ("V2", "v*, партнёр силён"), ("V2", "v*, партнёр слаб"))) and "_повторы" not in xb,
        f"мир E: доли V2 по парным повторам — вторым способом {shares2(WE)}; повторы бутстрепа в вывод не попадают")
    # мир F (парность повторов V2): шум cells на сильных задачах — от сида 0, на слабых — от сида 1 (почти независимы); рост без шума.
    # Сильные: cells 0,976 + сдвиг → v* = 0,95 + сдвиг/0,08; слабые: 0,656 + сдвиг → v* = 0,9 + сдвиг/0,1; сдвиг 0,04·(k − 1)/11 при k копиях
    # своего сида: сильные 0,9045 / 0,95 / 0,9955 / «выше 1» (k₀ = 0, 1, 2, ≥ 3), слабые 0,8636 / 0,9 / 0,9364 / 0,9727 / «выше 1» (k₁ = 0…3, ≥ 4).
    # По парам «не выше» ≈ 0,35·0,26 + 0,38·0,07 ≈ 0,12 → V2 None; при сравнении по рангам (не по парам) «выше» 0,987 → было бы 1.
    fF, eF = arms(.62, G(.72), .12, .25); fF["cells"] = [.976] * 4 + [.91, .976, .656, .656]
    WF = world(fF, eF, old_end={"cells": .75, "grow100": .69, "grow50": .79}, eps=False)
    for s in range(12):
        c = WF["cells"][s]["curve"][-1]["new_in"]
        for j in (0, 1, 2, 3, 5): c[j] += .04 if s == 0 else -.04 / 11
        for j in (6, 7): c[j] += .04 if s == 1 else -.04 / 11
    EF = expectations(WF); sF = shares2(WF)
    chk(EF["V2"]["исход"] is None and (EF["V2"]["доля повторов: сильные выше"], EF["V2"]["не выше"]) == sF and .8 < sF[0] < .95,
        f"мир F: v* сильных и слабых от разных сидов — V2 None, доли по парам вторым способом {sF} (по рангам было бы 0,987 — 1)")
    ED = expectations(world(*arms(.62, G(.72), .12, .25), cut_last=[("talk", 4)]))
    chk(all(v["исход"] is None for v in ED.values() if "исход" in v) and "шаги" in ED, "у одной ветви одного сида нет последней точки — все исходы None")
    runs["talk"][4]["child_sha"] = "y"; E2 = expectations(runs, ceil)
    chk(all(v["исход"] is None for k, v in E2.items() if "исход" in v) and "замок" in E2, "расхождение детства у сида — все исходы None (замок)")
    runs["talk"][4]["child_sha"] = "x4"; runs["cells"][3]["preserve"] = {"maxdp": .01, "flips": 1}
    chk(expectations(runs, ceil)["S2"]["исход"] == 0, "S2 видит несохранённую функцию")
    FINAL = 400000; chk(all(v["исход"] is None for v in expectations(runs, ceil).values() if "исход" in v), "последняя точка не та — исходы None"); FINAL = 300000
    del runs["cells"][5]; chk(expectations(runs, ceil)["C1"]["исход"] is None and cross_stats(runs, "cells") is None, "нет сида — исход None, точки перехода нет")
    # исправления по проверке кода: V2 при двух цензурированных; два файла одной ветви и сида; цепочка; одно детство у разных сидов
    chk(gt("выше 1", "выше 1") is None and gt("ниже 0", "ниже 0") is None and gt("выше 1", .97) == 1 and gt(.97, "выше 1") == 0 and gt(.5, "ниже 0") == 1
        and gt(.5, .5) == 0, "V2: обе «выше 1» или обе «ниже 0» — None; иначе «выше 1» как 1, «ниже 0» как 0")
    tmp2 = tempfile.mkdtemp(); json.dump(json.load(open(os.path.join(tmp, "talk_s4.json"))), open(os.path.join(tmp2, "talk_s4.json"), "w"))
    R2 = load([tmp, tmp2])
    chk(bool(checks(R2)["два файла ветви и сида"]) and "замок" in expectations(R2, ceil) and "замок" not in expectations(load([tmp]), ceil),
        "два файла одной ветви и сида (папка-повтор) — замок; без повтора замка нет")
    def lockwith(arm, s, **kw):
        rr = {a: dict(r_) for a, r_ in R0.items()}; rr[arm][s] = {**R0[arm][s], **kw}; return "замок" in expectations(rr, ceil)
    rr = {a: {s: ({**d, "child_sha": "x6"} if s == 7 and d["child_sha"] else d) for s, d in r_.items()} for a, r_ in R0.items()}; cr = checks(rr)
    chk(lockwith("grow75", 2, reps=1) and lockwith("grow90", 2, v=.95) and lockwith("cells", 2, steps1=3000) and lockwith("talk", 2, new=NEW8[::-1])
        and cr["одно детство у разных сидов"] == [[6, 7]] and not cr["детство расходится (ветвь, сид)"] and "замок" in expectations(rr, ceil),
        "цепочка: маски, v, длина детства, порядок задач — замок; одно детство у сидов 6 и 7 (внутри сида всё сходится) — замок")
    def calib_with(arm, s, **kw):
        rr = {a: dict(r_) for a, r_ in R0.items()}; rr[arm][s] = {**R0[arm][s], **kw}; return calib_ok(rr, ceil)
    rr5 = {a: dict(r_) for a, r_ in R0.items()}; del rr5["scratch"][5]
    chk(calib_ok(R0, ceil) and not calib_with("talk", 4, child_sha="y") and not calib_with("grow75", 2, reps=1) and not calib_ok(rr5, ceil)
        and not calib_with("cells", 2, curve=R0["cells"][2]["curve"][:-1]),
        "calib_ok: без замков, с последней точкой 300 000 и всеми сидами у 14 ветвей — да; детство, цепочка, нет сида у scratch, нет последней точки — нет")
    SEEDS = [0, 1, 2]; dry = calib_ok(R0, ceil); SEEDS = list(range(12))
    chk(not dry and not calib_ok(R0) and calib_ok(R0, ceil), "calib_ok: сухой прогон (сиды не 0–11) и сводка без потолка — нет")
    # посылки ожиданий (находка 3 второго раунда; проверки и мутанты к ним — мои): S2 у одной ветви одного сида — нет; детство (старые 1–7 в конце,
    # по сидам): все 0,79 — нет, все 0,81 — да; сид 0 — 0,9, прочие 0,79 — среднее 0,7992 — нет; сид 0 — 0,1, прочие 0,9 — 0,8333 — да (среднее, а не сид 0)
    def calib_child(qs):
        rr = {a: dict(r_) for a, r_ in R0.items()}
        for s, q in enumerate(qs): rr["grow100"][s] = {**R0["grow100"][s], "child": R0["grow100"][s]["child"][:-1] + [{**R0["grow100"][s]["child"][-1], "old_in": [q] * 8}]}
        return calib_ok(rr, ceil)
    chk(not calib_with("cells", 3, preserve={"maxdp": .01, "flips": 1}) and not calib_with("grow0", 7, preserve=None) and calib_with("growr100", 3, preserve={"maxdp": .5, "flips": 9})
        and not calib_child([.79] * 12) and calib_child([.81] * 12) and not calib_child([.9] + [.79] * 11) and calib_child([.1] + [.9] * 11),
        "calib_ok: сборка не сохранила функцию (cells, сид 3; нет записи у grow0) — нет, у growr100 не проверяется; детство по среднему сидов: 0,79 — нет, 0,81 — да")
    # main на заглушке: строка «в калибровку» и calib_ok в json (угадывание — заглушка: guess_in читает kid/social.py, которого нет в папке мутантов)
    import io, contextlib
    cf, jf = os.path.join(tmp2, "ceil.json"), os.path.join(tmp2, "sum.json"); json.dump(ceil, open(cf, "w")); g0 = globals()["guess_in"]; buf = io.StringIO()
    globals()["guess_in"] = lambda: [.1] * 8
    try:
        with contextlib.redirect_stdout(buf): main([tmp, "--ceiling", cf, "--json", jf])
    finally: globals()["guess_in"] = g0
    out = buf.getvalue(); js = json.load(open(jf))
    chk("в калибровку: да" in out and js["calib_ok"] is True and {k: v.get("исход", k) for k, v in js["expectations"].items()} == want and SEEDS == list(range(12)),
        "main на заглушке с потолком: «в калибровку: да», calib_ok в json, исходы — как у expectations")
    tmp3 = tempfile.mkdtemp(); jf3 = os.path.join(tmp3, "sum.json"); buf = io.StringIO()  # только grow100 и cells: бутстрепа нет, быстро
    for a in ("grow100", "cells"):
        for s in range(12): shutil.copy(os.path.join(tmp, f"{a}_s{s}.json"), tmp3)
    globals()["guess_in"] = lambda: [.1] * 8
    try:
        with contextlib.redirect_stdout(buf): main([tmp3, "--ceiling", cf, "--json", jf3])
    finally: globals()["guess_in"] = g0
    chk("в калибровку: НЕТ" in buf.getvalue() and json.load(open(jf3))["calib_ok"] is False, "main на неполных ветвях: «в калибровку: НЕТ», calib_ok false в json")
    shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(tmp2, ignore_errors=True); shutil.rmtree(tmp3, ignore_errors=True)  # заглушки ~10 МБ на запуск — не оставлять во временной папке
    print("ИТОГ:", "самопроверка прошла" if good else "ЕСТЬ ПРОВАЛЫ"); return good


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
