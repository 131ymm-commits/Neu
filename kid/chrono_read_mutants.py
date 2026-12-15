"""Мутанты kid/chrono_read.py (ворота 5 для кода исходов волны chrono): каждая — одна механическая правка кода сводки до самопроверки
(всё до «def selftest():»); самопроверка мутанта должна упасть.
A — мои (автор кода, 15.12). Урок № 417: мутанты автора повторяют его слепые пятна; поэтому рядом — набор B, который написал проверяющий
агент (Opus), не видя набора A; его патч к самопроверке внесён (docs/2026-12-15_kid_chrono.md, §6). A2 — мои к правкам после проверки
(находки 8–11), B2 — проверяющего к тем же правкам (его файл дословно), A3 — мои к полной сверке cfg (его находки B2-1, B2-2);
B3 — проверяющего к той же сверке, B3G — его же: снятые мутанты, переложенные на новый код (оба файла дословно).
Снятые (GONE) — мутанты A2 и B2 к строкам, которые полная сверка cfg заменила; неприменимы по построению и в счёт убитых не идут.
python3 kid/chrono_read_mutants.py [--src путь/chrono_read.py] [--jobs 4] [--only подстрока] [--list] — --list печатает только применимость;
иначе сначала контроль (код без правки проходит самопроверку во временной папке, иначе выход 2), затем «убит / ЖИВ» по каждому; код выхода 1,
если жив хоть один или правка неприменима."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
argv = sys.argv[1:]
def opt(k, default):
    if k in argv: i = argv.index(k); return argv[i + 1]
    return default
KID = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.abspath(opt("--src", os.path.join(KID, "chrono_read.py")))
JOBS = int(opt("--jobs", os.cpu_count() or 1)); ONLY = opt("--only", "")
src = open(SRC).read(); cut = src.index("def selftest():"); head, tail = src[:cut], src[cut:]
A = [
 # постоянные
 ('A сиды 90–98', 'SEEDS = list(range(90, 100))', 'SEEDS = list(range(90, 99))'),
 ('A день 700', 'DAYS = 800;', 'DAYS = 700;'),
 ('A длины 3–6', 'LENS = (4, 5, 6, 7)', 'LENS = (3, 4, 5, 6)'),
 ('A длины 4–7 и 10', 'LENS = (4, 5, 6, 7)', 'LENS = (4, 5, 6, 7, 10)'),
 ('A решена ≥ 0,8', 'SOLVED = .9', 'SOLVED = .8'),
 ('A r4 без строки на столбец', 'R4 = ("dot", "c00", "c01", "c10")', 'R4 = ("c00", "c01", "c10")'),
 ('A r4 с [1][1]', 'R4 = ("dot", "c00", "c01", "c10")', 'R4 = ("dot", "c00", "c01", "c10", "c11")'),
 ('A c00 — задача 26', '"c00": "25", "c01": "26"', '"c00": "26", "c01": "25"'),
 ('A c11 — задача 27', '"c10": "27", "c11": "28"', '"c10": "28", "c11": "27"'),
 # load, meas
 ('A load: второй файл сида побеждает молча', 'if s["seed"] in R[a]: R[a].setdefault("_dup", []).append((a, s["seed"])); continue', 'pass'),
 ('A meas: медиана по длинам', 'float(np.mean([f["mm_len"][t][str(L)] for L in LENS]))', 'float(np.median([f["mm_len"][t][str(L)] for L in LENS]))'),
 ('A meas: прежние — 29 задач', 'f["ood10_per"][:24]', 'f["ood10_per"][:29]'),
 ('A meas: прежние — 23 задачи', 'f["ood10_per"][:24]', 'f["ood10_per"][:23]'),
 ('A meas: new по r4', 'm["new"] = float(np.mean([m[k] for k in NEW]))', 'm["new"] = float(np.mean([m[k] for k in R4]))'),
 # decide
 ('A decide: ≥ вместо >', 'return 1 if lo > thr else', 'return 1 if lo >= thr else'),
 ('A decide: < вместо ≤', 'else 0 if hi <= thr else None', 'else 0 if hi < thr else None'),
 ('A decide: 0 по нижнему краю', 'else 0 if hi <= thr else None', 'else 0 if lo <= thr else None'),
 ('A decide: без проверки nan', 'if ci is None or any(x != x for x in ci): return None', 'if ci is None: return None'),
 # locks
 ('A locks: без двух файлов', 'if R[a].get("_dup"): why.append', 'if False: why.append'),
 ('A locks: без дня', 'R[a][s]["days"] != DAYS or ', ''),
 ('A locks: без проверки chrono', 'R[a][s]["cfg"].get("chrono") != (None if a == "base" else 10)\n                              or ', ''),
 ('A locks: chrono любое', '!= (None if a == "base" else 10)', '!= (None if a == "base" else R[a][s]["cfg"].get("chrono"))'),
 ('A locks: без проверки постоянного', '\n                              or bool(R[a][s]["cfg"].get("chrono_const")) != (a == "chronoc")', ''),
 # diffs, analyse
 ('A diffs: y − x', 'meas(R[x][s])[key] - meas(R[y][s])[key]', 'meas(R[y][s])[key] - meas(R[x][s])[key]'),
 ('A Ch1 по new', '"Ch1": decide(c["chrono − base"]["r4"], ">")', '"Ch1": decide(c["chrono − base"]["new"], ">")'),
 ('A Ch1 по chronoc − base', '"Ch1": decide(c["chrono − base"]["r4"], ">")', '"Ch1": decide(c["chronoc − base"]["r4"], ">")'),
 ('A Ch2 по chrono − base', '"Ch2": decide(c["chrono − chronoc"]["r4"], ">")', '"Ch2": decide(c["chrono − base"]["r4"], ">")'),
 ('A Ch3 порог 0', '"Ch3": decide(c["chrono − base"]["old10"], ">", -.02)', '"Ch3": decide(c["chrono − base"]["old10"], ">", 0.)'),
 ('A Ch3 порог −0,01', '"Ch3": decide(c["chrono − base"]["old10"], ">", -.02)', '"Ch3": decide(c["chrono − base"]["old10"], ">", -.01)'),
 ('A Ch3 порог −0,03', '"Ch3": decide(c["chrono − base"]["old10"], ">", -.02)', '"Ch3": decide(c["chrono − base"]["old10"], ">", -.03)'),
 ('A Ch4 по c01', '"Ch4": decide(c["chrono − base"]["c00"], ">")', '"Ch4": decide(c["chrono − base"]["c01"], ">")'),
 ('A Ch4 по r4', '"Ch4": decide(c["chrono − base"]["c00"], ">")', '"Ch4": decide(c["chrono − base"]["r4"], ">")'),
 ('A Ch5 по chrono − base', '"Ch5": decide(c["chronoc − base"]["r4"], ">")', '"Ch5": decide(c["chrono − base"]["r4"], ">")'),
 ('A решена: > вместо ≥ и 0,95', 'meas(R[a][s])["c11"] >= SOLVED', 'meas(R[a][s])["c11"] > SOLVED + .05'),
 ('A решена: > вместо ≥', 'meas(R[a][s])["c11"] >= SOLVED', 'meas(R[a][s])["c11"] > SOLVED'),
 ('A замок не обнуляет исходы', 'if why: return {**out, "исходы": {k: None for k in ("Ch1", "Ch2", "Ch3", "Ch4", "Ch5")}}', 'pass'),
 # vs_pilot, main
 ('A Ch0: бит в бит по полям базы', 'R["base"][s]["final"].get(k) == v for k, v in P[s]["final"].items()', 'P[s]["final"].get(k) == v for k, v in R["base"][s]["final"].items()'),
 ('A Ch0: пилот − база', 'meas(R["base"][s])["r4"] - meas(P[s])["r4"]', 'meas(P[s])["r4"] - meas(R["base"][s])["r4"] + .02'),
 ('A Ch0: всегда 1', '"Ch0": 1 if ci[1] <= 0 <= ci[2] else 0}', '"Ch0": 1}'),
 ('A Ch0: без проверки сидов', 'if not all(s in P for s in SEEDS) or not all(s in R["base"] for s in SEEDS) or P.get("_dup"): return {"Ch0": None, "почему": "не все сиды"}', 'pass'),
 ('A main: json без исходов', 'json.dump(A, open(opts["json"], "w")', 'json.dump({k: v for k, v in A.items() if k != "исходы"}, open(opts["json"], "w")'),
 ('A main: --pilot не читается', 'if pilot: A["база против пилота MATMUL-2"]', 'if False: A["база против пилота MATMUL-2"]'),
]
A2 = [  # мои (автор кода) — к правкам после проверки (находки 8–11: малыш и ветви сида в замке, верхний горб [1][1], r4 на 10 и 13 цифрах,
        # повтор сида базы в Ch0); урок № 417 — к ним нужен и набор проверяющего (B2)
 ('A2 HUMP 0,9', 'HUMP = .8', 'HUMP = .9'),
 ('A2 KID: H 180', '"H": 90, "train_len": 7', '"H": 180, "train_len": 7'),
 ('A2 KID без dreamfresh', ', "dreamfresh": 1}  # малыш', '}  # малыш'),
 ('A2 r4_10 читает 13', 'for L in ("10", "13"): m["r4_" + L] = float(np.mean([f["mm_len"][NEW[k]][L] for k in R4]))', 'for L in ("10", "13"): m["r4_" + L] = float(np.mean([f["mm_len"][NEW[k]]["13"] for k in R4]))'),
 ('A2 r4_10 по пяти задачам', '[f["mm_len"][NEW[k]][L] for k in R4]', '[f["mm_len"][NEW[k]][L] for k in NEW]'),
 ('A2 замок малыша выключен', 'if s in R[a] and (any(R[a][s]["cfg"].get(k) != v for k, v in KID.items()) or "maxstage_new" in R[a][s]["cfg"]):', 'if False:'),
 ('A2 замок малыша без maxstage_new', ' or "maxstage_new" in R[a][s]["cfg"]):', '):'),
 ('A2 замок малыша по any → all', 'any(R[a][s]["cfg"].get(k) != v for k, v in KID.items())', 'all(R[a][s]["cfg"].get(k) != v for k, v in KID.items())'),
 ('A2 сверка ветвей выключена', 'and not strip(R["base"][s]["cfg"]) == strip(R["chrono"][s]["cfg"]) == strip(R["chronoc"][s]["cfg"]):', 'and False:'),
 ('A2 сверка ветвей без chronoc', '== strip(R["chrono"][s]["cfg"]) == strip(R["chronoc"][s]["cfg"]):', '== strip(R["chrono"][s]["cfg"]):'),
 ('A2 сверка ветвей пропускает lr', 'if k not in ("chrono", "chrono_const")}', 'if k not in ("chrono", "chrono_const", "lr")}'),
 ('A2 горб ≥ вместо >', '["c11"] > HUMP for s in SEEDS', '["c11"] >= HUMP for s in SEEDS'),
 ('A2 горб без сида 99', '["c11"] > HUMP for s in SEEDS))', '["c11"] > HUMP for s in SEEDS[:-1]))'),
 ('A2 горб по SOLVED', '["c11"] > HUMP for s in SEEDS', '["c11"] >= SOLVED for s in SEEDS'),
 ('A2 Ch0: повтор сида базы не виден', 'if R["base"].get("_dup"): return {"Ch0": None, "почему": "сид базы в двух файлах"}', 'pass'),
]
B = [  # набор проверяющего агента (Opus, 15.12; написан до чтения набора A; файл проверяющего review/B.py — дословно)
    # --- постоянные
    ("B сиды с 91", "SEEDS = list(range(90, 100))", "SEEDS = list(range(91, 100))"),
    ("B порог решённой 0,95", "SOLVED = .9", "SOLVED = .95"),
    ("B r4 с [1][1] вместо [1][0]", 'R4 = ("dot", "c00", "c01", "c10")', 'R4 = ("dot", "c00", "c01", "c11")'),
    # --- meas
    ("B длины без 4", "for L in LENS]))", "for L in LENS[1:]]))"),
    ("B r4 — медиана", 'm["r4"] = float(np.mean(', 'm["r4"] = float(np.median('),
    ("B прежние — медиана", 'm["old10"] = float(np.mean(f["ood10_per"][:24]))', 'm["old10"] = float(np.median(f["ood10_per"][:24]))'),
    ("B прежние — 23 задачи", 'f["ood10_per"][:24]', 'f["ood10_per"][:23]'),
    ("B незнание из self", 'm["ign"] = float(f["ign"])', 'm["ign"] = float(f["self"])'),
    # --- decide
    ("B decide без проверки nan", "if ci is None or any(x != x for x in ci): return None", "if ci is None: return None"),
    ("B decide по точке", "lo, hi = ci[1], ci[2]", "lo, hi = ci[0], ci[2]"),
    ("B decide нестрого снизу", "return 1 if lo > thr", "return 1 if lo >= thr"),
    ("B decide строго сверху", "0 if hi <= thr else None", "0 if hi < thr else None"),
    ("B порог по умолчанию 0,001", "def decide(ci, rel, thr=0.):", "def decide(ci, rel, thr=.001):"),
    # --- исходы: какая мера и какая пара
    ("B Ch1 по dot", 'decide(c["chrono − base"]["r4"], ">")', 'decide(c["chrono − base"]["dot"], ">")'),
    ("B Ch2 по c00", 'decide(c["chrono − chronoc"]["r4"], ">")', 'decide(c["chrono − chronoc"]["c00"], ">")'),
    ("B Ch3 против chronoc", 'decide(c["chrono − base"]["old10"], ">", -.02)', 'decide(c["chrono − chronoc"]["old10"], ">", -.02)'),
    ("B Ch3 порог −0,025", '["old10"], ">", -.02)', '["old10"], ">", -.025)'),
    ("B Ch4 против chronoc", 'decide(c["chrono − base"]["c00"], ">")', 'decide(c["chrono − chronoc"]["c00"], ">")'),
    ("B Ch5 по new", 'decide(c["chronoc − base"]["r4"], ">")', 'decide(c["chronoc − base"]["new"], ">")'),
    # --- разности и интервалы
    ("B разности наоборот", "meas(R[x][s])[key] - meas(R[y][s])[key]", "meas(R[y][s])[key] - meas(R[x][s])[key]"),
    ("B разности без сида 99", "meas(R[y][s])[key] for s in SEEDS])", "meas(R[y][s])[key] for s in SEEDS[:-1]])"),
    ("B 90-процентный интервал", "meas(R[y][s])[key] for s in SEEDS])", "meas(R[y][s])[key] for s in SEEDS], .95)"),
    ("B решена строго выше", '["c11"] >= SOLVED', '["c11"] > SOLVED'),
    ("B решена без сида 99", '["c11"] >= SOLVED for s in SEEDS))', '["c11"] >= SOLVED for s in SEEDS[:-1]))'),
    # --- замки
    ("B замок: пропуск сида 90 не виден", "miss = [s for s in SEEDS if s not in R[a]]", "miss = [s for s in SEEDS[1:] if s not in R[a]]"),
    ("B замок: день больше 800 проходит", 'R[a][s]["days"] != DAYS', 'R[a][s]["days"] < DAYS'),
    ("B замок без проверки постоянного", '\n                              or bool(R[a][s]["cfg"].get("chrono_const")) != (a == "chronoc")', ""),
    ("B замок без базы", "for a, name in ARMS.items():", "for a, name in list(ARMS.items())[1:]:"),
    ("B замок при двух причинах", "    if why: return {**out,", "    if len(why) > 1: return {**out,"),
    # --- Ch0
    ("B Ch0: повтор сида в пилоте не виден", ' or P.get("_dup"): return', ": return"),
    ("B Ch0: без проверки сидов базы", ' or not all(s in R["base"] for s in SEEDS)', ""),
    ("B Ch0: 90-процентный интервал", 'meas(P[s])["r4"] for s in SEEDS])', 'meas(P[s])["r4"] for s in SEEDS], .95)'),
    ("B Ch0: бит в бит по any", "same = sum(all(", "same = sum(any("),
    ("B Ch0: нестрого снизу", '"Ch0": 1 if ci[1] <= 0', '"Ch0": 1 if ci[1] < 0'),
    # --- main
    ("B main: только первая папка задания", "R = load(argv); A = analyse(R)", "R = load(argv[:1]); A = analyse(R)"),
    ("B main: пилот без первой папки", "pilot = argv[i + 1:]", "pilot = argv[i + 2:]"),
    ("B main: печать без замка", "for k, v in A.items(): print(", "for k, v in list(A.items())[1:]: print("),
]


def run(code):
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(os.path.join(os.path.dirname(SRC), "tstat.py"), d)
        open(os.path.join(d, "chrono_read.py"), "w").write(code)
        try:
            r = subprocess.run([sys.executable, os.path.join(d, "chrono_read.py"), "--selftest"], capture_output=True, text=True, timeout=600,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, cwd=d)
        except subprocess.TimeoutExpired: return True, "время вышло"
        why = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith("ПРОВАЛ") or "Error" in l][:1]
        return r.returncode != 0, why[0][:150] if why else ""


def one(m):
    name, a, b = m
    if head.count(a) != 1: return name, None, f"правка найдена {head.count(a)} раз, а не один"
    return (name, *run(head.replace(a, b) + tail))


# набор B2 проверяющего — его файл scratchpad B2.py (md5 99e37244…, записан 15.12 в 11:44:58 UTC до чтения A2) дословно:
# Набор мутантов B2 проверяющего: новые строки kid/chrono_read.py после проверки (HUMP, KID, r4_10/r4_13, замки малыша и ветвей, горб, Ch0 при повторе базы).
# Написан до чтения набора A2. Каждый — одна механическая правка кода до `def selftest():`; «было» встречается там ровно один раз.
B2 = [
    # постоянные и KEYS
    ("B2 HUMP 0,85", "HUMP = .8", "HUMP = .85"),
    ("B2 KEYS без r4_13", '"self", "r4_10", "r4_13"]', '"self", "r4_10"]'),
    # meas: r4 вне длины обучения
    ("B2 r4_10 и r4_13 по длине 10", 'f["mm_len"][NEW[k]][L] for k in R4]', 'f["mm_len"][NEW[k]]["10"] for k in R4]'),
    ("B2 r4 вне длины — медиана", 'm["r4_" + L] = float(np.mean(', 'm["r4_" + L] = float(np.median('),
    ("B2 r4 вне длины — без [1][0]", 'f["mm_len"][NEW[k]][L] for k in R4]', 'f["mm_len"][NEW[k]][L] for k in R4[:3]]'),
    ("B2 r4 вне длины — по пяти задачам", 'f["mm_len"][NEW[k]][L] for k in R4]', 'f["mm_len"][NEW[k]][L] for k in NEW]'),
    # замок малыша (KID)
    ("B2 KID: только order", 'for k, v in KID.items())', 'for k, v in list(KID.items())[3:4])'),
    ("B2 KID: нет ключа — как верный", 'R[a][s]["cfg"].get(k) != v', 'R[a][s]["cfg"].get(k, v) != v'),
    ("B2 KID-петля без сида 90", '        for s in SEEDS:\n            if s in R[a] and (any(', '        for s in SEEDS[1:]:\n            if s in R[a] and (any('),
    ("B2 KID только у базы", 'if s in R[a] and (any(', 'if a == "base" and s in R[a] and (any('),
    ("B2 maxstage_new не виден", ' or "maxstage_new" in R[a][s]["cfg"]', ''),
    # замок «ветви различаются не только chrono»
    ("B2 strip: только base и chrono", ' == strip(R["chronoc"][s]["cfg"])', ''),
    ("B2 strip: убирает ещё ewc", 'if k not in ("chrono", "chrono_const")}', 'if k not in ("chrono", "chrono_const", "ewc")}'),
    ("B2 strip: убирает ещё lr", 'if k not in ("chrono", "chrono_const")}', 'if k not in ("chrono", "chrono_const", "lr")}'),
    ("B2 strip-петля без сида 99", '    for s in SEEDS:\n        if all(s in R[a] for a in ARMS)', '    for s in SEEDS[:-1]:\n        if all(s in R[a] for a in ARMS)'),
    # верхний горб [1][1]
    ("B2 горб: ≥ вместо >", '["c11"] > HUMP', '["c11"] >= HUMP'),
    ("B2 горб по SOLVED", '["c11"] > HUMP', '["c11"] > SOLVED'),
    ("B2 горб без сида 99", '> HUMP for s in SEEDS))', '> HUMP for s in SEEDS[:-1]))'),
    # Ch0 при повторе сида базы
    ("B2 Ch0: повтор базы не виден", 'if R["base"].get("_dup"): return {"Ch0": None, "почему": "сид базы в двух файлах"}', 'pass'),
    ("B2 Ch0: повтор chrono вместо базы", 'if R["base"].get("_dup"): return', 'if R["chrono"].get("_dup"): return'),
]

# A3 — мои, 15.12, к полной сверке cfg (находки B2-1 и B2-2 проверяющего); написаны после его отчёта B2
A3 = [
 ('A3 CFG_REG: lr 0,002', '"lr": 0.001, "noise"', '"lr": 0.002, "noise"'),
 ('A3 CFG_REG без wd', '"noise": 0.0, "wd": 0.0,\n', '"noise": 0.0,\n'),
 ('A3 CFG_REG без ключей KID', '"curio_mode": "ign", **KID}', '"curio_mode": "ign"}'),
 ('A3 CFG_REG: dream bad', '"dream": "good", "ewc"', '"dream": "bad", "ewc"'),
 ('A3 CHRONO без chrono_const', 'CHRONO = ("chrono", "chrono_const")', 'CHRONO = ("chrono",)'),
 ('A3 CHRONO с lr', 'CHRONO = ("chrono", "chrono_const")', 'CHRONO = ("chrono", "chrono_const", "lr")'),
 ('A3 замок малыша выключен', 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if False:'),
 ('A3 замок малыша только по базе', 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and cfg_off(R["base"][s]["cfg"]):'),
 ('A3 замок малыша без chronoc', 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and a != "chronoc" and cfg_off(R[a][s]["cfg"]):'),
 ('A3 причина без ключей', "по ключам {cfg_off(R[a][s]['cfg'])}\")", '")'),
 ('A3 cfg_off: ключи chrono не исключены', 'if k not in CHRONO and (', 'if ('),
 ('A3 cfg_off: пропавший ключ не виден', 'for k in set(cf) | set(CFG_REG) if', 'for k in set(cf) if'),
 ('A3 cfg_off: лишний ключ не виден', 'for k in set(cf) | set(CFG_REG) if', 'for k in set(CFG_REG) if'),
 ('A3 cfg_off: значения не сверяются', ' or cf[k] != CFG_REG[k]))', '))'),
 ('A3 Ch0: сверка дня и cfg выключена', '    if off: return {"Ch0": None', '    if False: return {"Ch0": None'),
 ('A3 Ch0: без дня', 'if x["days"] != DAYS or x["cfg"] != CFG_REG]', 'if x["cfg"] != CFG_REG]'),
 ('A3 Ch0: cfg без ключей chrono', 'or x["cfg"] != CFG_REG]', 'or cfg_off(x["cfg"])]'),
 ('A3 Ch0: только пилот', '(("пилот", P[s]), ("база", R["base"][s]))', '(("пилот", P[s]),)'),
 ('A3 Ch0: только база', '(("пилот", P[s]), ("база", R["base"][s]))', '(("база", R["base"][s]),)'),
 ('A3 Ch0: база — это chrono', '("база", R["base"][s])) if', '("база", R["chrono"][s])) if'),
 ('A3 Ch0: причина без перечня', 'в регистрации: {off}"}', 'в регистрации"}'),
]

# сняты: строки, на которые они правили, заменены полной сверкой cfg (находка B2-1) — правка неприменима по построению
GONE = {n: "строки заменены полной сверкой cfg (находка B2-1, 15.12)" for n in (
    "A2 замок малыша выключен", "A2 замок малыша без maxstage_new", "A2 замок малыша по any → all", "A2 сверка ветвей выключена",
    "A2 сверка ветвей без chronoc", "A2 сверка ветвей пропускает lr", "B2 KID: только order", "B2 KID: нет ключа — как верный",
    "B2 KID-петля без сида 90", "B2 KID только у базы", "B2 maxstage_new не виден", "B2 strip: только base и chrono",
    "B2 strip: убирает ещё ewc", "B2 strip: убирает ещё lr", "B2 strip-петля без сида 99")}

# набор B3 проверяющего — его файл scratchpad review/B3.py (md5 2815a72e…, записан 15.12 в 12:06 UTC до чтения A3) дословно:
B3 = [
    # CFG_REG и CHRONO
    ("B3 CFG_REG: ewc 10", '"ewc": 20.0, "lr": 0.001', '"ewc": 10.0, "lr": 0.001'),
    ("B3 CFG_REG без dream", '"sleep": 1, "dream": "good", "ewc"', '"sleep": 1, "ewc"'),
    ("B3 CFG_REG без KID", '"curio_mode": "ign", **KID}', '"curio_mode": "ign"}'),
    ("B3 CFG_REG: поверх KID H 180", '"curio_mode": "ign", **KID}', '"curio_mode": "ign", **KID, "H": 180}'),
    ("B3 CHRONO без chrono_const", 'CHRONO = ("chrono", "chrono_const")', 'CHRONO = ("chrono",)'),
    ("B3 CHRONO плюс maxstage_new", 'CHRONO = ("chrono", "chrono_const")', 'CHRONO = ("chrono", "chrono_const", "maxstage_new")'),
    # cfg_off
    ("B3 cfg_off: лишний ключ не виден", 'k not in cf or k not in CFG_REG or cf[k] != CFG_REG[k]', 'k not in cf or (k in CFG_REG and cf[k] != CFG_REG[k])'),
    ("B3 cfg_off: пропавший ключ не виден", 'k not in cf or k not in CFG_REG or cf[k] != CFG_REG[k]', 'k in cf and (k not in CFG_REG or cf[k] != CFG_REG[k])'),
    ("B3 cfg_off: только ключи cf", 'for k in set(cf) | set(CFG_REG) if', 'for k in set(cf) if'),
    ("B3 cfg_off: только ключи CFG_REG", 'for k in set(cf) | set(CFG_REG) if', 'for k in set(CFG_REG) if'),
    ("B3 cfg_off: & вместо |", 'for k in set(cf) | set(CFG_REG) if', 'for k in set(cf) & set(CFG_REG) if'),
    ("B3 cfg_off: ключи chrono не исключены", 'if k not in CHRONO and (k not in cf', 'if (k not in cf'),
    ("B3 cfg_off: исключён только chrono", 'if k not in CHRONO and (k not in cf', 'if k != "chrono" and (k not in cf'),
    ("B3 cfg_off: and → or", 'if k not in CHRONO and (k not in cf', 'if k not in CHRONO or (k not in cf'),
    ("B3 cfg_off: list вместо sorted", 'return sorted(k for k in set(cf)', 'return list(k for k in set(cf)'),
    ("B3 cfg_off: только первый ключ", 'cf[k] != CFG_REG[k]))', 'cf[k] != CFG_REG[k]))[:1]'),
    # строка замка
    ("B3 замок: cfg базы у всех ветвей", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and cfg_off(R["base"][s]["cfg"]):'),
    ("B3 замок: только при двух ключах", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and len(cfg_off(R[a][s]["cfg"])) > 1:'),
    ("B3 замок: без сида 90", '        for s in SEEDS:\n            if s in R[a] and cfg_off(', '        for s in SEEDS[1:]:\n            if s in R[a] and cfg_off('),
    ("B3 замок: без сида 99", '        for s in SEEDS:\n            if s in R[a] and cfg_off(', '        for s in SEEDS[:-1]:\n            if s in R[a] and cfg_off('),
    ("B3 замок: причина по cfg базы", "по ключам {cfg_off(R[a][s]['cfg'])}", "по ключам {cfg_off(R['base'][s]['cfg'])}"),
    # vs_pilot
    ("B3 Ch0: день не смотрит", 'if x["days"] != DAYS or x["cfg"] != CFG_REG]', 'if x["cfg"] != CFG_REG]'),
    ("B3 Ch0: cfg не смотрит", 'if x["days"] != DAYS or x["cfg"] != CFG_REG]', 'if x["days"] != DAYS]'),
    ("B3 Ch0: день только меньше", 'if x["days"] != DAYS or x["cfg"] != CFG_REG]', 'if x["days"] < DAYS or x["cfg"] != CFG_REG]'),
    ("B3 Ch0: cfg без ключей chrono (cfg_off)", 'if x["days"] != DAYS or x["cfg"] != CFG_REG]', 'if x["days"] != DAYS or cfg_off(x["cfg"])]'),
    ("B3 Ch0: только пилот", 'for w, x in (("пилот", P[s]), ("база", R["base"][s]))', 'for w, x in (("пилот", P[s]),)'),
    ("B3 Ch0: только база", 'for w, x in (("пилот", P[s]), ("база", R["base"][s]))', 'for w, x in (("база", R["base"][s]),)'),
    ("B3 Ch0: база → chrono", 'for w, x in (("пилот", P[s]), ("база", R["base"][s]))', 'for w, x in (("пилот", P[s]), ("база", R["chrono"][s]))'),
    ("B3 Ch0: без сида 90", '    off = [(w, s) for s in SEEDS for', '    off = [(w, s) for s in SEEDS[1:] for'),
    ("B3 Ch0: без сида 99", '    off = [(w, s) for s in SEEDS for', '    off = [(w, s) for s in SEEDS[:-1] for'),
    ("B3 Ch0: off только при двух", '    if off: return {"Ch0": None', '    if len(off) > 1: return {"Ch0": None'),
    ("B3 Ch0: off не запирает", '    if off: return {"Ch0": None, "почему": f"день или cfg не как в регистрации: {off}"}', '    pass'),
    ("B3 Ch0: off до проверки сидов",
     '    if not all(s in P for s in SEEDS) or not all(s in R["base"] for s in SEEDS) or P.get("_dup"): return {"Ch0": None, "почему": "не все сиды"}\n'
     '    off = [(w, s) for s in SEEDS for w, x in (("пилот", P[s]), ("база", R["base"][s])) if x["days"] != DAYS or x["cfg"] != CFG_REG]\n',
     '    off = [(w, s) for s in SEEDS for w, x in (("пилот", P[s]), ("база", R["base"][s])) if x["days"] != DAYS or x["cfg"] != CFG_REG]\n'
     '    if not all(s in P for s in SEEDS) or not all(s in R["base"] for s in SEEDS) or P.get("_dup"): return {"Ch0": None, "почему": "не все сиды"}\n'),
]

# набор B3G проверяющего — его файл review/B3G.py (md5 75dd3fa0…) дословно: снятые мутанты A2 и B2, переложенные на новый код
B3G = [  # снятые (GONE) мутанты A2 и B2, переложенные на новый код как аналоги
    ("B3G ← A2 замок малыша выключен", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if False:'),
    ("B3G ← A2 без maxstage_new, B2 maxstage_new не виден", 'if k not in CHRONO and (k not in cf', 'if k not in CHRONO + ("maxstage_new",) and (k not in cf'),
    ("B3G ← A2 any → all (все ключи KID разом)", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and set(KID) <= set(cfg_off(R[a][s]["cfg"])):'),
    ("B3G ← A2 сверка ветвей выключена, B2 KID только у базы", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if a == "base" and s in R[a] and cfg_off(R[a][s]["cfg"]):'),
    ("B3G ← A2 без chronoc, B2 strip только base и chrono", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):', 'if s in R[a] and a != "chronoc" and cfg_off(R[a][s]["cfg"]):'),
    ("B3G ← A2 пропускает lr, B2 strip убирает lr", 'if k not in CHRONO and (k not in cf', 'if k not in CHRONO + ("lr",) and (k not in cf'),
    ("B3G ← B2 strip убирает ewc", 'if k not in CHRONO and (k not in cf', 'if k not in CHRONO + ("ewc",) and (k not in cf'),
    ("B3G ← B2 KID только order", 'or cf[k] != CFG_REG[k]))', 'or (k not in KID or k == "order") and cf[k] != CFG_REG[k]))'),
    ("B3G ← B2 KID нет ключа как верный", '(k not in cf or k not in CFG_REG or cf[k] != CFG_REG[k])', '(k not in CFG_REG or cf.get(k, CFG_REG[k]) != CFG_REG[k])'),
    ("B3G регресс: сверка только ключей KID", 'for k in set(cf) | set(CFG_REG) if', 'for k in set(KID) if'),
]

# B3X — разовый мутант проверяющего из review/adhoc/one_mut.py (дословно): жил на моей адаптации его проверки «одна ветвь, прочий ключ»
B3X = [("B3X одна ветвь не так — названы все ветви сида", 'if s in R[a] and cfg_off(R[a][s]["cfg"]):',
        'if s in R[a] and any(cfg_off(R[x][s]["cfg"]) for x in ARMS if s in R[x]):')]

todo = [m for m in A + A2 + A3 + B + B2 + B3 + B3G + B3X if ONLY in m[0]]
if "--list" in argv:
    for m in todo: print(("снят  " if head.count(m[1]) != 1 and m[0] in GONE else "НЕПРИМЕНИМ  " if head.count(m[1]) != 1 else "") + m[0])
    print(f"мутантов {len(todo)}; неприменимых {sum(head.count(m[1]) != 1 for m in todo)}, из них снятых {sum(head.count(m[1]) != 1 and m[0] in GONE for m in todo)}"); sys.exit(0)
bad, why = run(src)
if bad: print("ИСХОДНЫЙ КОД НЕ ПРОХОДИТ САМОПРОВЕРКУ во временной папке — мутанты не считаются:", why); sys.exit(2)
print("контроль: исходный код проходит самопроверку")
with ThreadPoolExecutor(JOBS) as ex: res = list(ex.map(one, todo))
alive = []; gone = []
for name, killed, why in res:
    if killed is None and name in GONE: print(f"снят   {name} ({GONE[name]})"); gone.append(name); continue
    if killed is None: print(f"НЕПРИМЕНИМ  {name} ({why})"); alive.append(name); continue
    print(("убит   " if killed else "ЖИВ    ") + name + ("  — " + why if why else ""))
    if not killed: alive.append(name)
print(f"источник {SRC}; мутантов {len(todo)} (A {sum(m in A for m in todo)}, A2 {sum(m in A2 for m in todo)}, A3 {sum(m in A3 for m in todo)}, B {sum(m in B for m in todo)}, B2 {sum(m in B2 for m in todo)}, B3 {sum(m in B3 for m in todo)}, B3G {sum(m in B3G for m in todo)}, B3X {sum(m in B3X for m in todo)}); снятых (строки заменены): {len(gone)}; живых или неприменимых: {len(alive)}", alive)
sys.exit(1 if alive else 0)
