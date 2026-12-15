"""Мутанты kid/chrono_read.py (ворота 5 для кода исходов волны chrono): каждая — одна механическая правка кода сводки до самопроверки
(всё до «def selftest():»); самопроверка мутанта должна упасть.
A — мои (автор кода, 15.12). Урок № 417: мутанты автора повторяют его слепые пятна; поэтому рядом — набор B, который пишет проверяющий
агент, не видя набора A (docs/2026-12-15_kid_chrono.md, «Ворота»).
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
B = [  # набор проверяющего агента (пишется им, не автором кода): см. docs/2026-12-15_kid_chrono.md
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


todo = [m for m in A + B if ONLY in m[0]]
if "--list" in argv:
    for m in todo: print(("НЕПРИМЕНИМ  " if head.count(m[1]) != 1 else "") + m[0])
    print(f"мутантов {len(todo)}; неприменимых {sum(head.count(m[1]) != 1 for m in todo)}"); sys.exit(0)
bad, why = run(src)
if bad: print("ИСХОДНЫЙ КОД НЕ ПРОХОДИТ САМОПРОВЕРКУ во временной папке — мутанты не считаются:", why); sys.exit(2)
print("контроль: исходный код проходит самопроверку")
with ThreadPoolExecutor(JOBS) as ex: res = list(ex.map(one, todo))
alive = []
for name, killed, why in res:
    if killed is None: print(f"НЕПРИМЕНИМ  {name} ({why})"); alive.append(name); continue
    print(("убит   " if killed else "ЖИВ    ") + name + ("  — " + why if why else ""))
    if not killed: alive.append(name)
print(f"источник {SRC}; мутантов {len(todo)} (A {sum(m in A for m in todo)}, B {sum(m in B for m in todo)}); живых или неприменимых: {len(alive)}", alive)
sys.exit(1 if alive else 0)
