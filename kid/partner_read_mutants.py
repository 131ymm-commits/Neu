"""Мутанты kid/partner_read.py (ворота 5 для кода вердикта SOCIAL-3): каждая — одна механическая правка кода сводки до самопроверки
(всё до «def selftest():»); самопроверка мутанта должна упасть. Мутанты написаны проверяющим, а не автором кода (урок № 417).
Правка — пара (было, стало) или список пар: берётся первая, чья «было» встречается в коде сводки ровно один раз; так один мутант бьёт
правило исхода второго раунда, а на коде первого раунда — прежнее место (скрипт целиком применяется к обоим).
M — 104 мутанта (первый раунд; у V1–V3, crossover и V2 первой стоит пара для второго раунда: окно по интервалу бутстрепа, 10 знаков,
повторы с keep=True); MF — ещё 11, если в коде есть исправления первого раунда проверки (def gt: V2 при цензуре, замок на два файла одной
ветви и сида, на цепочку и на одно детство у разных сидов); M2 — ещё 70, если есть код второго раунда (def window3: V1 и V3 по интервалу
бутстрепа с цензурой ±∞, V2 по парным повторам, paired_t сводки с 10 знаками, gates и calib_ok, r4, описательные поля «по точке»);
M3 — ещё 2, если calib_ok проверяет сухой прогон и потолок (правка второго раунда проверки).
M4 — ещё 9, если в коде есть child_end: мои (автор кода) к моим правкам после второго раунда — посылки ожиданий в calib_ok (сборка сохранила
функцию A, детство выучено; находка 3) и main на заглушке (находка 9). Урок № 417: мутанты автора повторяют его слепые пятна — поэтому
только к этим строкам; полный набор к ним — при следующей проверке другим агентом.
Не включены (разбор — в отчётах проверки, docs/2026-12-15_kid_partner.md):
- первый раунд: эквивалентный «checks: sha[s] = … вместо setdefault» (сравнение с предыдущей ветвью сида, а не с первой): замок — флаг
  «есть расхождение», он тот же, меняется только список пар в печати; «load: первый файл побеждает» (setdefault вместо присваивания):
  разница только при двух файлах одной ветви и сида — это замок, а не тест; практически эквивалентные «N1: ≥ вместо >», «S4: > 0,1 вместо ≥»
  (разница только когда граница интервала после округления — до 10 знаков, в первом раунде до 4 — равна порогу) и «S3: > 0,8 вместо ≥»
  (только когда среднее долей верных ровно 0,8); «val: auc» и «diff: key_y» (не вызывается) — вне ожиданий;
- второй раунд — EQ (запуск только с --eq, в счёт не идут): «нижний край интервала ceil вместо int» и «верхний int вместо ceil» — при B,
  кратном 40 (2000 у исходов V, 400 в самопроверке), индексы те же (50 и 1949; 10 и 389); различаются при B = 20, 100, 500, где берётся
  одна точка v*. (main самопроверкой второго раунда не вызывался; после него — вызывается с заглушкой guess_in, мутанты main — в M4.)
python3 kid/partner_read_mutants.py [--src путь/partner_read.py] [--jobs 4] [--only подстрока] [--list] [--eq] — --list печатает только
применимость (какая пара берётся), без прогона; иначе сначала контроль (код без правки проходит самопроверку, иначе выход 2), затем
«убит / ЖИВ» по каждому; код выхода 1, если жив хоть один или правка неприменима."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
argv = sys.argv[1:]
def opt(k, default):
    if k in argv: i = argv.index(k); return argv[i + 1]
    return default
KID = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.abspath(opt("--src", os.path.join(KID, "partner_read.py")))
JOBS = int(opt("--jobs", os.cpu_count() or 1)); ONLY = opt("--only", "")
src = open(SRC).read(); cut = src.index("def selftest():"); head, tail = src[:cut], src[cut:]  # мутируется только код сводки, не самопроверка
M = [
 # константы (PREREG: сиды 0–11, 8 задач, группы задач, шаги 300 000 и 30 000, ветви с сохранением функции, сетка видимости)
 ('SEEDS 0–10', 'SEEDS = list(range(12));', 'SEEDS = list(range(11));'),
 ('ALL8: 7 задач', 'ALL8 = list(range(8))', 'ALL8 = list(range(7))'),
 ('партнёр силён: mod 9 вместо переносов', '"партнёр силён": [0, 1, 2, 3, 5]', '"партнёр силён": [0, 1, 2, 3, 4]'),
 ('партнёр слаб: переносы вместо Σ aₜbₜ', '"партнёр слаб": [6, 7]', '"партнёр слаб": [5, 7]'),
 ('EARLY 20 000', 'FINAL, EARLY = 300000, 30000', 'FINAL, EARLY = 300000, 20000'),
 ('FINAL 290 000', 'FINAL, EARLY = 300000, 30000', 'FINAL, EARLY = 290000, 30000'),
 ('PRESERVE без talk', '"cellscut", "talk", "cut"]', '"cellscut", "cut"]'),
 ('PRESERVE без see100', '"grow0", "see100", "cells"', '"grow0", "cells"'),
 ('GROWV: v у grow90 и grow95 переставлены', '("grow90", .9), ("grow95", .95)', '("grow90", .95), ("grow95", .9)'),
 # load, point, val
 ('load: сид 12 не отбрасывается', [('d["seed"] in SEEDS: runs', 'd["seed"] in SEEDS + [12]: runs'), ('d["seed"] in SEEDS:  #', 'd["seed"] in SEEDS + [12]:  #')]),
 ('load: без фильтра child_sha', 'if "child_sha" in d and d["seed"] in SEEDS', 'if d["seed"] in SEEDS'),
 ('point: последняя точка — curve[-2]', 'if step is None: return d["curve"][-1]', 'if step is None: return d["curve"][-2]'),
 ('point: шаг ≥ вместо ==', 'if c["step"] == step), None)', 'if c["step"] >= step), None)'),
 ('forget: первая точка детства', 'np.mean(d["child"][-1]["old_in"]) - np.mean(point(d, step)["old_in"])', 'np.mean(d["child"][0]["old_in"]) - np.mean(point(d, step)["old_in"])'),
 ('forget: знак', 'np.mean(d["child"][-1]["old_in"]) - np.mean(point(d, step)["old_in"])', 'np.mean(point(d, step)["old_in"]) - np.mean(d["child"][-1]["old_in"])'),
 ('forget: точка 0 уроков', 'np.mean(point(d, step)["old_in"]))', 'np.mean(point(d, 0)["old_in"]))'),
 ('val: медиана по задачам', 'return float(np.mean([p[key][j] for j in tasks]))', 'return float(np.median([p[key][j] for j in tasks]))'),
 ('val: только задача 0', '[p[key][j] for j in tasks]', '[p[key][0] for j in tasks]'),
 ('val: без проверки ключа', 'if p is None or key not in p: return None', 'if p is None: return None'),
 # full, diff
 ('full: any вместо all', 'return all(set(SEEDS) <= set(runs.get(a, {})) for a in arms)', 'return any(set(SEEDS) <= set(runs.get(a, {})) for a in arms)'),
 ('full: пересечение вместо подмножества', 'set(SEEDS) <= set(runs.get(a, {}))', 'set(SEEDS) & set(runs.get(a, {}))'),
 ('diff: y − x', 'return paired_t([p - q for p, q in d])', 'return paired_t([q - p for p, q in d])'),
 ('diff: без проверки None', 'if any(p is None or q is None for p, q in d): return None', 'pass'),
 ('diff: без проверки полноты', 'if not full(runs, [x, y]): return None', 'pass'),
 # decide
 ('decide >: lo ≥ порога', '(lo > thr if rel == ">" else lo >= thr)', '(lo >= thr if rel == ">" else lo >= thr)'),
 ('decide ≥: lo > порога', '(lo > thr if rel == ">" else lo >= thr)', '(lo > thr if rel == ">" else lo > thr)'),
 ('decide >: исход 0 при hi ≤ порога', '0 if hi < thr else None', '0 if hi <= thr else None'),
 ('decide >: исход 0 по нижней границе', '0 if hi < thr else None', '0 if lo < thr else None'),
 ('decide <: исход 1 по нижней границе', 'return 1 if hi < thr else 0 if lo > thr else None', 'return 1 if lo < thr else 0 if lo > thr else None'),
 ('decide <: исход 0 по верхней границе', 'return 1 if hi < thr else 0 if lo > thr else None', 'return 1 if hi < thr else 0 if hi > thr else None'),
 ('decide: ">=" уходит в ветку "<"', 'if rel in (">", ">="):', 'if rel == ">":'),
 ('decide: без проверки None', 'if ci is None: return None', 'pass'),
 ('decide: точка вместо нижней границы', 'm, lo, hi = ci', 'lo, m, hi = ci'),
 # crossover, num
 ('crossover: «выше 1» и при равенстве', 'if d[vs[-1]] < 0: return "выше 1"', 'if d[vs[-1]] <= 0: return "выше 1"'),
 ('crossover: проигрыш и при равенстве', 'if d[lo] < 0: return round(', 'if d[lo] <= 0: return round('),
 ('crossover: интерполяция от hi', 'return round(lo + (hi - lo)', 'return round(hi - (hi - lo)'),
 ('crossover: соседи через одну', 'zip(vs[-2::-1], vs[::-1])', 'zip(vs[-3::-1], vs[::-1])'),
 ('crossover: без интерполяции', [('round(lo + (hi - lo) * (-d[lo]) / (d[hi] - d[lo]), 10)', 'round(lo, 10)'),
                                 ('round(lo + (hi - lo) * (-d[lo]) / (d[hi] - d[lo]), 4)', 'round(lo, 4)')]),
 ('crossover: 2 знака', [('/ (d[hi] - d[lo]), 10)', '/ (d[hi] - d[lo]), 2)'), ('/ (d[hi] - d[lo]), 4)', '/ (d[hi] - d[lo]), 2)')]),
 ('crossover: сортировка по убыванию', 'vs = sorted(g); d =', 'vs = sorted(g, reverse=True); d ='),
 ('crossover: «ниже 0» → «выше 1»', 'return "ниже 0"', 'return "выше 1"'),
 ('num: «выше 1» как 0,95', '1. if x == "выше 1"', '.95 if x == "выше 1"'),
 ('num: «ниже 0» как 0,5', '0. if x == "ниже 0" else x', '.5 if x == "ниже 0" else x'),
 # cross_stats
 ('cross_stats: рост на шаге EARLY', 'val(runs[a][s], "new_in", None, tasks)', 'val(runs[a][s], "new_in", EARLY, tasks)'),
 ('cross_stats: партнёр по new_ood', 'val(runs[partner][s], pkey, None, tasks)', 'val(runs[partner][s], "new_ood", None, tasks)'),
 ('cross_stats: полнота только у партнёра', 'if not full(runs, arms + [partner]): return None', 'if not full(runs, [partner]): return None'),
 ('cross_stats: точка без сида 0', 'v0 = crossover(curve(SEEDS), part(SEEDS))', 'v0 = crossover(curve(SEEDS[1:]), part(SEEDS[1:]))'),
 ('cross_stats: бутстреп без повторов', 'ss = list(r.choice(SEEDS, len(SEEDS)))', 'ss = list(SEEDS)'),
 ('cross_stats: процентили 5–95', 'for q in (2.5, 50, 97.5)]', 'for q in (5, 50, 95)]'),
 ('cross_stats: доля «выше 1» на число сидов', 'round(vals.count("выше 1") / B, 4)', 'round(vals.count("выше 1") / len(SEEDS), 4)'),
 ('cross_stats: другой поток бутстрепа', 'r = np.random.default_rng(0); vals', 'r = np.random.default_rng(1); vals'),
 ('cross_stats: B = 200', 'B=2000, shift=None', 'B=200, shift=None'),
 # checks
 ('checks: scratch без отпечатка не пропускается', 'if d["child_sha"] is None: continue', 'pass'),
 ('checks: == вместо !=', 'sha[s] != d["child_sha"]', 'sha[s] == d["child_sha"]'),
 ('checks: допуск |ΔP| 1e-2', '["maxdp"] < 1e-4', '["maxdp"] < 1e-2'),
 ('checks: смены ответа не считаются', ' and d["preserve"]["flips"] == 0)]', ')]'),
 ('checks: смены ответа ≤ 1', '["flips"] == 0)]', '["flips"] <= 1)]'),
 ('checks: preserve None — не нарушение', 'if not (d.get("preserve") and d["preserve"]["maxdp"] < 1e-4 and d["preserve"]["flips"] == 0)]',
  'if d.get("preserve") and not (d["preserve"]["maxdp"] < 1e-4 and d["preserve"]["flips"] == 0)]'),
 # ceil_of, full_vis
 ('ceil_of: только задача 0', '["task"][j] for j in tasks]', '["task"][0] for j in tasks]'),
 ('ceil_of: ключ str(round(v, 1))', 'ceil["ceiling"][str(v)]', 'ceil["ceiling"][str(round(v, 1))]'),
 ('full_vis: n по верным', 'n = sum(F[j][t][1] for j in ALL8 for t in range(7))', 'n = sum(F[j][t][0] for j in ALL8 for t in range(7))'),
 ('full_vis: без весов', 'ys.append(sum(F[j][t][1] * L[j][t] for j in ALL8 for t in range(7)) / n)', 'ys.append(float(np.mean(L)))'),
 # expectations: замки и пометки
 ('замок выключен', [('lock = bool(c["детство расходится (ветвь, сид)"])', 'lock = False'), ('lock = bool(why)', 'lock = False')]),
 ('final_ok: any вместо all', 'final_ok = all(d["curve"][-1]["step"] == FINAL', 'final_ok = any(d["curve"][-1]["step"] == FINAL'),
 ('final_ok не гасит исходы', 'None if lock or not final_ok else outcome', 'None if lock else outcome'),
 ('sign: порог по умолчанию 0,01', 'def sign(name, x, y, rel, thr=0., key', 'def sign(name, x, y, rel, thr=.01, key'),
 ('S1: знак >', 'sign("S1", "grow0", "cells", "<")', 'sign("S1", "grow0", "cells", ">")'),
 ('S1 без пометки «проверка исправности»', 'E["S1"]["вид"] = "проверка исправности"', 'pass'),
 ('S2 без проверки полноты', 'have = full(runs, PRESERVE)', 'have = True'),
 ('S3 порог 0,9', 'int(np.mean(ch) >= .8)', 'int(np.mean(ch) >= .9)'),
 ('S3 порог 0,7', 'int(np.mean(ch) >= .8)', 'int(np.mean(ch) >= .7)'),
 ('S3 по первой точке детства', 'runs["grow100"][s]["child"][-1]["old_in"]', 'runs["grow100"][s]["child"][0]["old_in"]'),
 ('S4 порог 0,2', 'decide(f, ">=", .1)', 'decide(f, ">=", .2)'),
 ('S4 порог 0,05', 'decide(f, ">=", .1)', 'decide(f, ">=", .05)'),
 ('S4 по grow50', 'paired_t([val(runs["grow100"][s], "forget") for s in SEEDS])', 'paired_t([val(runs["grow50"][s], "forget") for s in SEEDS])'),
 ('S4 без пометки «проверка исправности»', 'put("S4", decide(f, ">=", .1), вид="проверка исправности",', 'put("S4", decide(f, ">=", .1),'),
 # expectations: точка перехода
 ('V1: нижняя граница 0,95', [('window3(X["интервал 95 % (цензура ±∞)"], .9, 1.)', 'window3(X["интервал 95 % (цензура ±∞)"], .95, 1.)'), ('.9 < X["v*"] <= 1)', '.95 < X["v*"] <= 1)')]),
 ('V1: нижняя граница 0,85', [('window3(X["интервал 95 % (цензура ±∞)"], .9, 1.)', 'window3(X["интервал 95 % (цензура ±∞)"], .85, 1.)'), ('.9 < X["v*"] <= 1)', '.85 < X["v*"] <= 1)')]),
 ('V1: «выше 1» как 1', [('window3(X["интервал 95 % (цензура ±∞)"], .9, 1.)', 'window3([num(q) for q in X["интервал 95 % (цензура ±∞)"]], .9, 1.)'),
                        ('int(isinstance(X["v*"], float) and .9 < X["v*"] <= 1)', 'int(.9 < num(X["v*"]) <= 1)')]),
 ('V2: ≥', [('int(num(xs["v*"]) > num(xw["v*"]))', 'int(num(xs["v*"]) >= num(xw["v*"]))'), ('return int(num(a) > num(b))', 'return int(num(a) >= num(b))')]),
 ('V2: группы перепутаны', [('cross_stats(runs, "cells", PARTNER["партнёр силён"], keep=True), cross_stats(runs, "cells", PARTNER["партнёр слаб"], keep=True)',
                            'cross_stats(runs, "cells", PARTNER["партнёр слаб"], keep=True), cross_stats(runs, "cells", PARTNER["партнёр силён"], keep=True)'),
                           ('cross_stats(runs, "cells", PARTNER["партнёр силён"]), cross_stats(runs, "cells", PARTNER["партнёр слаб"])',
                            'cross_stats(runs, "cells", PARTNER["партнёр слаб"]), cross_stats(runs, "cells", PARTNER["партнёр силён"])')]),
 ('V2: против talk', [('xs, xw = cross_stats(runs, "cells", PARTNER["партнёр силён"], keep=True), cross_stats(runs, "cells", PARTNER["партнёр слаб"], keep=True)', 'xs, xw = cross_stats(runs, "talk", PARTNER["партнёр силён"], keep=True), cross_stats(runs, "talk", PARTNER["партнёр слаб"], keep=True)'),
                      ('xs, xw = cross_stats(runs, "cells", PARTNER["партнёр силён"]), cross_stats(runs, "cells", PARTNER["партнёр слаб"])',
                       'xs, xw = cross_stats(runs, "talk", PARTNER["партнёр силён"]), cross_stats(runs, "talk", PARTNER["партнёр слаб"])')]),
 ('V3: верхняя граница 0,8', [('window3(Y["интервал 95 % (цензура ±∞)"], .5, .75)', 'window3(Y["интервал 95 % (цензура ±∞)"], .5, .8)'), ('.5 < Y["v*"] <= .75)', '.5 < Y["v*"] <= .8)')]),
 ('V3: верхняя граница 0,7', [('window3(Y["интервал 95 % (цензура ±∞)"], .5, .75)', 'window3(Y["интервал 95 % (цензура ±∞)"], .5, .7)'), ('.5 < Y["v*"] <= .75)', '.5 < Y["v*"] <= .7)')]),
 ('V3: нижняя граница 0,55', [('window3(Y["интервал 95 % (цензура ±∞)"], .5, .75)', 'window3(Y["интервал 95 % (цензура ±∞)"], .55, .75)'), ('.5 < Y["v*"] <= .75)', '.55 < Y["v*"] <= .75)')]),
 ('V3: против cut', 'Y = cross_stats(runs, "talk")', 'Y = cross_stats(runs, "cut")'),
 # expectations: сравнения ветвей
 ('C1: против talk', 'sign("C1", "grow100", "cells", ">")', 'sign("C1", "grow100", "talk", ">")'),
 ('C3: порог 0,3', 'sign("C3", "cells", "cellscut", ">=", .2)', 'sign("C3", "cells", "cellscut", ">=", .3)'),
 ('C3: порог 0,1', 'sign("C3", "cells", "cellscut", ">=", .2)', 'sign("C3", "cells", "cellscut", ">=", .1)'),
 ('C3: > вместо ≥', 'sign("C3", "cells", "cellscut", ">=", .2)', 'sign("C3", "cells", "cellscut", ">", .2)'),
 ('C4: порог 0,15', 'sign("C4", "talk", "cut", ">=", .1)', 'sign("C4", "talk", "cut", ">=", .15)'),
 ('C4: порог 0,05', 'sign("C4", "talk", "cut", ">=", .1)', 'sign("C4", "talk", "cut", ">=", .05)'),
 ('G2 на последней точке', 'sign("G2", "grow100", "growr100", ">", step=EARLY)', 'sign("G2", "grow100", "growr100", ">")'),
 ('G2 против scratch', 'sign("G2", "grow100", "growr100", ">", step=EARLY)', 'sign("G2", "grow100", "scratch", ">", step=EARLY)'),
 ('G4 на последней точке', 'sign("G4", "grow100", "scratch", ">", step=EARLY)', 'sign("G4", "grow100", "scratch", ">")'),
 ('G5 против growr100', 'sign("G5", "grow100", "see100", ">")', 'sign("G5", "grow100", "growr100", ">")'),
 ('G6 против scratch', 'sign("G6", "cells", "scratchcells", ">")', 'sign("G6", "cells", "scratch", ">")'),
 ('G7 на последней точке', 'sign("G7", "cells", "scratchcells", ">", step=EARLY)', 'sign("G7", "cells", "scratchcells", ">")'),
 ('F2: знак', 'sign("F2", "cells", "grow100", ">", key="old_in")', 'sign("F2", "grow100", "cells", ">", key="old_in")'),
 ('F2: old_ood', 'sign("F2", "cells", "grow100", ">", key="old_in")', 'sign("F2", "cells", "grow100", ">", key="old_ood")'),
 ('N1: потолок при 0,9', 'g = paired_t([(ceil_of(ceil, .75)', 'g = paired_t([(ceil_of(ceil, .9)'),
 ('N1: grow90 вместо grow75', 'val(runs["grow75"][s])) - (1', 'val(runs["grow90"][s])) - (1'),
 ('N1: grow95 вместо grow100', '(1 - val(runs["grow100"][s]))', '(1 - val(runs["grow95"][s]))'),
 ('N1: без «1 −»', '- (1 - val(runs["grow100"][s]))', '- (val(runs["grow100"][s]))'),
]
MF = [  # только для версии с исправлениями по проверке кода (есть def gt): V2 при цензуре, два файла одной ветви и сида, цепочка
 ('gt: обе «выше 1» — 0 вместо None', 'if isinstance(a, str) and a == b: return None', 'if isinstance(a, str) and a == b: return 0'),
 ('load: второй файл не помечается', 'if old is not None: d["_dup"] = old.get("_dup", []) + [old["_file"]]', 'pass'),
 ('замок без двух файлов', '"детство расходится (ветвь, сид)", "два файла ветви и сида", "одно детство', '"детство расходится (ветвь, сид)", "одно детство'),
 ('замок без одного детства у разных сидов', '"два файла ветви и сида", "одно детство у разных сидов", "цепочка', '"два файла ветви и сида", "цепочка'),
 ('цепочка: маски не проверяются', 'd.get("reps") != (REPS if 0 < gv[a] < 1 else 1)', 'False'),
 ('цепочка: порядок задач не проверяется', ' or d.get("new") != NEW8', ''),
 ('цепочка: длина детства не проверяется', '(d["child_sha"] is not None and d["steps1"] != STEPS1)', 'False'),
 ('цепочка: v не проверяется', 'd["v"] != gv[a] or ', ''),
 ('STEPS1 3000', 'STEPS1, REPS = 100000, 16', 'STEPS1, REPS = 3000, 16'),
 ('замок без цепочки', '"одно детство у разных сидов", "цепочка не как в PREREG (ветвь, сид)") if c[k]}', '"одно детство у разных сидов") if c[k]}'),
 ('gt: None только при обеих «выше 1»', 'if isinstance(a, str) and a == b: return None', 'if a == b == "выше 1": return None'),
]
IV, IY = 'X["интервал 95 % (цензура ±∞)"]', 'Y["интервал 95 % (цензура ±∞)"]'
EXT = '[uncens(ext[int(.025 * B)]), uncens(ext[int(np.ceil(.975 * B)) - 1])]'
M2 = [  # только для версии второго раунда (есть def window3): V1–V3 по интервалу бутстрепа и по парным повторам, paired_t сводки, calib_ok, r4
 # window3: окно (lo; hi], цензура ±∞
 ('window3: lo ≤ q1 (окно [lo; hi])', 'return 1 if lo < q1 and q2 <= hi', 'return 1 if lo <= q1 and q2 <= hi'),
 ('window3: q2 < hi (окно (lo; hi))', 'return 1 if lo < q1 and q2 <= hi', 'return 1 if lo < q1 and q2 < hi'),
 ('window3: 1 при пересечении с окном', 'return 1 if lo < q1 and q2 <= hi', 'return 1 if lo < q2 and q1 <= hi'),
 ('window3: верхняя граница окна не проверяется', 'return 1 if lo < q1 and q2 <= hi', 'return 1 if lo < q1'),
 ('window3: 0 при q2 < lo', 'else 0 if q2 <= lo or q1 > hi', 'else 0 if q2 < lo or q1 > hi'),
 ('window3: 0 при q1 ≥ hi', 'else 0 if q2 <= lo or q1 > hi', 'else 0 if q2 <= lo or q1 >= hi'),
 ('window3: 0 только по обе стороны (and)', 'else 0 if q2 <= lo or q1 > hi', 'else 0 if q2 <= lo and q1 > hi'),
 ('window3: 0 по нижнему краю интервала (q1 ≤ lo)', 'else 0 if q2 <= lo or q1 > hi', 'else 0 if q1 <= lo or q1 > hi'),
 ('window3: q1 и q2 перепутаны', 'q1, q2 = cens(iv[0]), cens(iv[1])', 'q2, q1 = cens(iv[0]), cens(iv[1])'),
 ('window3: без цензуры («выше 1» как 1, «ниже 0» как 0)', 'q1, q2 = cens(iv[0]), cens(iv[1])', 'q1, q2 = num(iv[0]), num(iv[1])'),
 ('window3: без проверки None', '    if iv is None: return None\n    q1, q2', '    q1, q2'),
 # share3: V2 по парным повторам
 ('share3: единиц ≥ 0,95', 'g.count(1) >= .975', 'g.count(1) >= .95'),
 ('share3: единиц > 0,975', 'g.count(1) >= .975', 'g.count(1) > .975'),
 ('share3: нулей ≥ 0,95', 'g.count(0) >= .975', 'g.count(0) >= .95'),
 ('share3: нулей > 0,975', 'g.count(0) >= .975', 'g.count(0) > .975'),
 ('share3: None как 0', 'g.count(0) >= .975 * len(g)', '(g.count(0) + g.count(None)) >= .975 * len(g)'),
 ('share3: None как 1', 'g.count(1) >= .975 * len(g)', '(g.count(1) + g.count(None)) >= .975 * len(g)'),
 ('share3: доли без None в знаменателе', 'return 1 if g.count(1) >= .975 * len(g) else 0 if g.count(0) >= .975 * len(g) else None',
  'n = len(g) - g.count(None); return 1 if g.count(1) >= .975 * n else 0 if g.count(0) >= .975 * n else None'),
 ('share3: большинство (0,5)', 'return 1 if g.count(1) >= .975 * len(g) else 0 if g.count(0) >= .975 * len(g) else None',
  'return 1 if g.count(1) >= .5 * len(g) else 0 if g.count(0) >= .5 * len(g) else None'),
 # интервал бутстрепа v*: индексы и цензура
 ('интервал: нижний край на ранг ниже', 'uncens(ext[int(.025 * B)])', 'uncens(ext[int(.025 * B) - 1])'),
 ('интервал: нижний край на ранг выше', 'uncens(ext[int(.025 * B)])', 'uncens(ext[int(.025 * B) + 1])'),
 ('интервал: верхний край на ранг выше', 'ext[int(np.ceil(.975 * B)) - 1]', 'ext[int(np.ceil(.975 * B))]'),
 ('интервал: верхний край на ранг ниже', 'ext[int(np.ceil(.975 * B)) - 1]', 'ext[int(np.ceil(.975 * B)) - 2]'),
 ('интервал: нижний край 5 %', 'ext[int(.025 * B)]', 'ext[int(.05 * B)]'),
 ('интервал: верхний край 95 %', 'ext[int(np.ceil(.975 * B)) - 1]', 'ext[int(np.ceil(.95 * B)) - 1]'),
 ('интервал: края перепутаны', EXT, '[uncens(ext[int(np.ceil(.975 * B)) - 1]), uncens(ext[int(.025 * B)])]'),
 ('интервал: без сортировки', 'ext = sorted(cens(x) for x in vals)', 'ext = [cens(x) for x in vals]'),
 ('интервал: по num («выше 1» как 1)', 'ext = sorted(cens(x) for x in vals)', 'ext = sorted(num(x) for x in vals)'),
 ('интервал: по точке v* (ширина 0)', EXT, '[v0, v0]'),
 # cens / uncens
 ('cens: «выше 1» → −∞', 'return np.inf if x == "выше 1"', 'return -np.inf if x == "выше 1"'),
 ('cens: «выше 1» → 1', 'return np.inf if x == "выше 1"', 'return 1. if x == "выше 1"'),
 ('cens: «ниже 0» → +∞', 'else -np.inf if x == "ниже 0" else x', 'else np.inf if x == "ниже 0" else x'),
 ('cens: «ниже 0» → 0', 'else -np.inf if x == "ниже 0" else x', 'else 0. if x == "ниже 0" else x'),
 ('uncens: метки перепутаны', 'return "выше 1" if x == np.inf else "ниже 0" if x == -np.inf else x', 'return "ниже 0" if x == np.inf else "выше 1" if x == -np.inf else x'),
 ('uncens: +∞ остаётся числом', 'return "выше 1" if x == np.inf', 'return x if x == np.inf'),
 # V2: парность повторов и описательные поля
 ('V2: повторы слабых сдвинуты на 1', [('zip(rs, rw, strict=True)]', 'zip(rs, rw[1:] + rw[:1], strict=True)]'), ('zip(rs, rw)]', 'zip(rs, rw[1:] + rw[:1])]')]),
 ('V2: повторы слабых перевёрнуты', [('zip(rs, rw, strict=True)]', 'zip(rs, rw[::-1], strict=True)]'), ('zip(rs, rw)]', 'zip(rs, rw[::-1])]')]),
 ('V2: повторы сопоставлены по рангу, а не по выборке', [('zip(rs, rw, strict=True)]', 'zip(sorted(rs, key=num), sorted(rw, key=num), strict=True)]'),
                                                        ('zip(rs, rw)]', 'zip(sorted(rs, key=num), sorted(rw, key=num))]')]),
 ('V2: у слабых свой поток бутстрепа (парность потеряна)', 'r = np.random.default_rng(0); vals', 'r = np.random.default_rng(int(len(tasks) == 2)); vals'),
 ('V2: у слабых B = 2001 (zip молча обрезает)', 'cross_stats(runs, "cells", PARTNER["партнёр слаб"], keep=True)', 'cross_stats(runs, "cells", PARTNER["партнёр слаб"], B=2001, keep=True)'),
 ('V2: исход по точке (как в первом раунде)', 'put("V2", None if g2 is None else share3(g2)', 'put("V2", None if g2 is None else gt(xs["v*"], xw["v*"])'),
 ('V2: pop без проверки None', '(xs.pop("_повторы") if xs else None)', 'xs.pop("_повторы")'),
 ('V2: повторы остаются в выводе (get вместо pop)', '(xs.pop("_повторы") if xs else None), (xw.pop("_повторы") if xw else None)',
  '(xs.get("_повторы") if xs else None), (xw.get("_повторы") if xw else None)'),
 ('cross_stats: повторы в выводе и без keep', 'if keep: out["_повторы"] = vals', 'out["_повторы"] = vals'),
 ('V2: доля «выше» считает нули', '"доля повторов: сильные выше": round(g2.count(1) / len(g2), 4)', '"доля повторов: сильные выше": round(g2.count(0) / len(g2), 4)'),
 ('V2: «не выше» считает единицы', '"не выше": round(g2.count(0) / len(g2), 4)', '"не выше": round(g2.count(1) / len(g2), 4)'),
 ('V2 описательно: группы перепутаны', '"по точке (описательно)": gt(xs["v*"], xw["v*"])', '"по точке (описательно)": gt(xw["v*"], xs["v*"])'),
 # V1, V3: правило исхода и описательное поле по точке
 ('V1: исход по точке (как в первом раунде)', f'window3({IV}, .9, 1.)', 'int(isinstance(X["v*"], float) and .9 < X["v*"] <= 1)'),
 ('V3: исход по точке (как в первом раунде)', f'window3({IY}, .5, .75)', 'int(isinstance(Y["v*"], float) and .5 < Y["v*"] <= .75)'),
 ('V1: против talk', 'X = cross_stats(runs, "cells"); put("V1"', 'X = cross_stats(runs, "talk"); put("V1"'),
 ('V1 описательно: нижняя граница 0,95', '.9 < X["v*"] <= 1)', '.95 < X["v*"] <= 1)'),
 ('V1 описательно: «выше 1» как 1', 'int(isinstance(X["v*"], float) and .9 < X["v*"] <= 1)', 'int(.9 < num(X["v*"]) <= 1)'),
 ('V3 описательно: верхняя граница 0,7', '.5 < Y["v*"] <= .75)', '.5 < Y["v*"] <= .7)'),
 # paired_t сводки: та же формула, что в tstat, решение по 10 знакам
 ('paired_t: ddof 0', 'float(d.std(ddof=1))', 'float(d.std(ddof=0))'),
 ('paired_t: z вместо t', 'h = tq(p, n - 1) *', 'h = 1.959964 *'),
 ('paired_t: df = n', 'tq(p, n - 1)', 'tq(p, n)'),
 ('paired_t: √(n − 1)', '/ np.sqrt(n)', '/ np.sqrt(n - 1)'),
 ('paired_t: p = 0,95', 'def paired_t(d, p=.975):', 'def paired_t(d, p=.95):'),
 ('paired_t: 4 знака', 'return [round(m, 10), round(m - h, 10), round(m + h, 10)]', 'return [round(m, 4), round(m - h, 4), round(m + h, 4)]'),
 ('paired_t: без округления', 'return [round(m, 10), round(m - h, 10), round(m + h, 10)]', 'return [m, m - h, m + h]'),
 ('paired_t: 6 знаков', 'return [round(m, 10), round(m - h, 10), round(m + h, 10)]', 'return [round(m, 6), round(m - h, 6), round(m + h, 6)]'),
 # gates, calib_ok
 ('gates: why без отбора непустых', '"цепочка не как в PREREG (ветвь, сид)") if c[k]}', '"цепочка не как в PREREG (ветвь, сид)")}'),
 ('calib_ok: без full', 'return not why and final_ok and full(runs, ARMS)', 'return not why and final_ok'),
 ('calib_ok: full только по PRESERVE', 'return not why and final_ok and full(runs, ARMS)', 'return not why and final_ok and full(runs, PRESERVE)'),
 ('calib_ok: без why', 'return not why and final_ok and full(runs, ARMS)', 'return final_ok and full(runs, ARMS)'),
 ('calib_ok: без final_ok', 'return not why and final_ok and full(runs, ARMS)', 'return not why and full(runs, ARMS)'),
 # crossover 10 → 4 знака; r4 (печать)
 ('crossover: 4 знака', '/ (d[hi] - d[lo]), 10)', '/ (d[hi] - d[lo]), 4)'),
 ('r4: 2 знака', 'if isinstance(x, float): return round(x, 4)', 'if isinstance(x, float): return round(x, 2)'),
 ('r4: словари не насквозь', 'if isinstance(x, dict): return {k: r4(v) for k, v in x.items()}', 'if isinstance(x, dict): return x'),
 ('r4: списки не насквозь', 'if isinstance(x, (list, tuple)): return [r4(v) for v in x]', 'if isinstance(x, (list, tuple)): return x'),
]
M3 = [  # только если calib_ok проверяет сухой прогон и потолок (правка второго раунда проверки)
 ('calib_ok: сухой прогон проходит', ' and SEEDS == list(range(12)) and ceil is not None', ' and ceil is not None'),
 ('calib_ok: без потолка проходит', ' and ceil is not None', ''),
]
M4 = [  # мои (автор кода), к правкам после второго раунда проверки: посылки ожиданий в calib_ok и main на заглушке
 ('M4 calib_ok: без посылки S2 (сборка)', ' and not c["функция A не сохранилась (ветвь, сид, preserve)"] and float', ' and float'),
 ('M4 calib_ok: без посылки S3 (детство)', ' and float(np.mean(child_end(runs))) >= .8', ''),
 ('M4 calib_ok: детство ≥ 0,7', 'float(np.mean(child_end(runs))) >= .8', 'float(np.mean(child_end(runs))) >= .7'),
 ('M4 calib_ok: детство ≥ 0,9', 'float(np.mean(child_end(runs))) >= .8', 'float(np.mean(child_end(runs))) >= .9'),
 ('M4 child_end: только первый сид', 'for s in SEEDS]  # S3', 'for s in SEEDS[:1]]  # S3'),
 ('M4 main: calib_ok без потолка', 'CO = calib_ok(runs, ceil)', 'CO = calib_ok(runs)'),
 ('M4 main: печать «да» и «НЕТ» наоборот', '"да" if CO else', '"да" if not CO else'),
 ('M4 main: в json calib_ok всегда true', '"calib_ok": CO}', '"calib_ok": True}'),
 ('M4 main: в json calib_ok наоборот', '"calib_ok": CO}', '"calib_ok": not CO}'),
]
EQ = [  # эквивалентны на всех вызовах, от которых зависят исходы (B = 2000; в самопроверке — B = 400): запуск только с --eq, в счёт не идут
 ('интервал: нижний край ceil вместо int', 'uncens(ext[int(.025 * B)])', 'uncens(ext[int(np.ceil(.025 * B))])'),
 ('интервал: верхний край int вместо ceil', 'ext[int(np.ceil(.975 * B)) - 1]', 'ext[int(.975 * B) - 1]'),
]


def pick(m):
    """(имя, old, new) или (имя, [(old, new), ...]) — первая пара, чья old встречается в коде сводки ровно один раз."""
    pairs = [(m[1], m[2])] if isinstance(m[1], str) else m[1]
    return next(((a, b) for a, b in pairs if head.count(a) == 1), None)


def run(code):
    """Самопроверка кода code во временной папке (рядом только tstat.py): (упала ли, первая строка ПРОВАЛ или ошибки)."""
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(os.path.join(os.path.dirname(SRC), "tstat.py"), d)
        open(os.path.join(d, "partner_read.py"), "w").write(code)
        try:
            r = subprocess.run([sys.executable, os.path.join(d, "partner_read.py"), "--selftest"], capture_output=True, text=True, timeout=900,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, cwd=d)
        except subprocess.TimeoutExpired: return True, "время вышло"
        why = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("ПРОВАЛ") or "Error" in l][:1]
        return r.returncode != 0, why[0][:150] if why else ""


def one(m):
    name = m[0]; ab = pick(m)
    if ab is None: return name, None, "правка не найдена ровно один раз"
    a, b = ab
    return (name, *run(head.replace(a, b) + tail))


todo = [m for m in (EQ if "--eq" in argv else M + (MF if "def gt(" in head else []) + (M2 if "def window3(" in head else [])
                     + (M3 if "SEEDS == list(range(12)) and ceil is not None" in head else []) + (M4 if "def child_end(" in head else [])) if ONLY in m[0]]
if "--list" in argv:  # только применимость: какая пара (было, стало) берётся для каждого мутанта
    for m in todo: print(("НЕПРИМЕНИМ  " if pick(m) is None else "") + m[0], "|", pick(m))
    print(f"мутантов {len(todo)}; неприменимых {sum(pick(m) is None for m in todo)}"); sys.exit(0)
# положительный контроль: код без правки проходит свою самопроверку в той же обстановке — иначе «убит» ничего не значит
bad, why = run(src)
if bad: print("ИСХОДНЫЙ КОД НЕ ПРОХОДИТ САМОПРОВЕРКУ во временной папке — мутанты не считаются:", why); sys.exit(2)
print("контроль: исходный код проходит самопроверку")
with ThreadPoolExecutor(JOBS) as ex: res = list(ex.map(one, todo))
alive = []
for name, killed, why in res:
    if killed is None: print(f"НЕПРИМЕНИМ  {name} ({why})"); alive.append(name); continue
    print(("убит   " if killed else "ЖИВ    ") + name + ("  — " + why if why else ""))
    if not killed: alive.append(name)
print(f"источник {SRC}; мутантов {len(todo)}; живых или неприменимых: {len(alive)}", alive); sys.exit(1 if alive else 0)
