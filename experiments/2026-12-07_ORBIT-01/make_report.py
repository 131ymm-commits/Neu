#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: собирает REPORT-ORBIT-01.md из вывода задания разбора теста. Текст — отсюда; числа — из json раннера.

Запуск: python3 experiments/2026-12-07_ORBIT-01/make_report.py <хеш коммита регистрации> [--draft]

Вход:
  gha_out/orbit01_test_an/   — вывод задания разбора: test.json, outcome.json, разборы при T − 50 и T + 50, recheck.json,
                               sens_drop100000.json, steps.txt, raw_status.txt, parts_check.txt, machine.txt, versions.txt;
  gha_out/orbit01_test_p*/   — журналы частей счёта: steps.txt, machine.txt, frozen_check.txt и имя файла части.
                               Файлы runs_part*.json генератор не разбирает: считает их сумму sha256 и сверяет её
                               с суммой, которую записало задание разбора (machine.txt);
  gha_par/orbit01_test_*.sh  — обёртки заданий (сверка текста, PREREG §12, п. 5);
  prereg_numbers.json, expectations_after_pilot.json, bets.json, frozen.json, PREREG-ORBIT-01.md — как в коммите регистрации;
  DEVIATIONS.md, report_notes.json (если есть), council_report.json (оценка совета; без него — с ключом --draft);
  pilot_numbers.json           — числа пилотов Б и расчёта мощности из json раннеров (make_pilot_numbers.py);
  gha_out/orbit01_posthoc_ever/ (если есть) — пост-хок задание: те же проверки по мере «хоть раз был не ниже T»;
  report_check.json (если есть) — разбор находок независимой проверки черновика (вердикт, основание, что сделано).

Вердиктов не выносит и ничего в них не пересчитывает: ярлыки и чтение — из outcome.json (outcome_orbit.py, заморожен).
Что делает сам:
  1) сверки PREREG §12, п. 5 (суммы frozen.json, суммы плана и ядра, текст обёрток, первая строка журнала каждой части);
  2) ветвь правила реестра по каждой из проверок K1, K2, K5, K6 (PREREG §6); строка правила ищется в тексте
     регистрации по её началу и называется в отчёте номером;
  3) правило знака у V4 (PREREG §4): «различие» с обратным знаком читается как не пройденный контроль;
  4) исходы ожиданий П1–П10 по правилам expectations_after_pilot.json (PREREG §10);
  5) таблицы;
  6) сверку строк таблиц пилотов PREREG с pilot_numbers.json и сверки пост-хок задания (шаги, суммы, самопроверка).
Числа, которых нет в json раннера как есть (минуты, суммы времени, счёт Брайера без зависимых строк, номера строк PREREG,
постоянные из текста регистрации), пишутся в report_numbers.json — для сверки `ledger.py audit`.
Если не сошлась любая сверка, отчёт не пишется: код 1 и список причин.
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(H))
REL = "experiments/2026-12-07_ORBIT-01"
AN = os.path.join(ROOT, "gha_out", "orbit01_test_an")
DRAFT = "--draft" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 1:
    print(__doc__)
    sys.exit(2)
REG = args[0]
DIFFERS, EQUIV, SMALL, UNSET = "различие", "эквивалентно", "различие меньше интересного", "не установлено"
AN_STEPS = ["сверка замороженных файлов", "служебные поля частей", "сверка хешей частей с регистрацией", "разбор",
            "пересчёт вторым способом", "исход и ставки", "параметры при сдвиге порога -50", "разбор при сдвиге порога -50",
            "исход при сдвиге порога -50", "параметры при сдвиге порога 50", "разбор при сдвиге порога 50",
            "исход при сдвиге порога 50", "чувствительность без сида 100000"]
CALL_PART = re.compile(r'exec bash experiments/2026-12-07_ORBIT-01/jobs/test_part\.sh (\d+) (\d+) "\$1"')
CALL_AN = 'exec bash experiments/2026-12-07_ORBIT-01/jobs/test_an.sh "$1"'


def J(*p):
    return json.load(open(os.path.join(*p), encoding="utf-8"))


def rd(*p):
    return open(os.path.join(*p), encoding="utf-8").read()


def sha_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def n(x, d=3):
    """Число по-русски: запятая, знак минус; хвостовые нули после запятой убраны."""
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "да" if x else "нет"
    if isinstance(x, int):
        return str(x).replace("-", "−")
    s = "%.*f" % (d, x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    return s.replace(".", ",").replace("-", "−")


def sg(x, d=3):
    """Со знаком: +0,1 или −0,1."""
    s = n(x, d)
    return s if s.startswith("−") or s == "0" else "+" + s


def pv(p):
    """p-значение: от 0,001 — десятичной дробью, меньше — в виде 1,2e−05."""
    if p is None:
        return "—"
    if p >= 0.001:
        return n(p, 4) if p < 0.01 else n(p, 3)
    return ("%.2g" % p).replace(".", ",").replace("-", "−")


def ru_nums(s):
    """Дроби в строке, написанной кодом разбора: точка -> запятая, дефис-минус -> минус, хвостовые нули убраны
    (как у n()). Имена условий (iso_l0.25) не трогает. Значений не меняет."""
    def f(m):
        frac = m.group(3) if m.group(4) else m.group(3).rstrip("0")
        return ("−" if m.group(1) == "-" else m.group(1)) + m.group(2) + ("," + frac if frac else "") + (m.group(4) or "").replace("-", "−")
    return re.sub(r"(?<![\w.,])([+-]?)(\d+)\.(\d+)(e[+-]?\d+)?(?![\w.])", f, s)


def ts(z):
    """2026-12-08T04:58:21Z -> 2026-12-08 04:58:21 (UTC)."""
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)Z", z)
    assert m, z
    return "%s %s" % (m.group(1), m.group(2))


def git(*a):
    return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True).stdout.strip()


def git_bytes(*a):
    return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True).stdout


def is_ancestor(a, b):
    return subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", a, b], capture_output=True).returncode == 0


def stop(reasons):
    print("отчёт не собран:")
    for p in reasons:
        print("  -", p)
    sys.exit(1)


problems = []


def need(ok, text):
    if not ok:
        problems.append(text)
    return bool(ok)


# ---------- регистрация: коммит, сумма frozen.json, файлы как в коммите
full = git("rev-parse", "--verify", "--quiet", REG + "^{commit}")
if not re.fullmatch(r"[0-9a-f]{40}", full or ""):
    stop(["коммит регистрации %s не найден" % REG])
if not os.path.isdir(AN):
    stop(["нет вывода задания разбора: gha_out/orbit01_test_an/"])
REG_MSG = git("log", "-1", "--format=%B", full)
REG_TIME = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%d %H:%M:%S", full],
                          capture_output=True, text=True, env=dict(os.environ, TZ="UTC")).stdout.strip()
m = re.search(r"sha256 frozen\.json: ([0-9a-f]{64})", REG_MSG)
FSUM_MSG = m.group(1) if m else None
need(FSUM_MSG is not None, "в сообщении коммита регистрации нет суммы frozen.json")
for name in ("frozen.json", "PREREG-ORBIT-01.md", "prereg_numbers.json", "expectations_after_pilot.json", "bets.json"):
    need(open(os.path.join(H, name), "rb").read() == git_bytes("show", "%s:%s/%s" % (full, REL, name)),
         "%s отличается от записанного в коммите регистрации" % name)
PREREG_LINES = git_bytes("show", "%s:%s/PREREG-ORBIT-01.md" % (full, REL)).decode("utf-8").split("\n")
FZ = J(H, "frozen.json")
PN = J(H, "prereg_numbers.json")
EXP = J(H, "expectations_after_pilot.json")
FSUM = sha_file(os.path.join(H, "frozen.json"))
need(FSUM == FSUM_MSG, "сумма frozen.json не равна сумме из сообщения коммита регистрации")
need(FSUM == PN.get("frozen_json_sha256"), "сумма frozen.json не равна записанной в prereg_numbers.json")
frozen_bad = [p for p, s in FZ["sha256"].items() if not os.path.exists(os.path.join(ROOT, p)) or sha_file(os.path.join(ROOT, p)) != s]
need(not frozen_bad, "замороженные файлы в рабочей копии отличаются от frozen.json: %s" % ", ".join(frozen_bad))
FROZEN_LINE = "%s  %s/frozen.json" % (FSUM, REL)
PARTS = PN["parts"]

# ---------- задание разбора: шаги, машина, сумма frozen.json
T = J(AN, "test.json")
O = J(AN, "outcome.json")
TM, TP = J(AN, "test_Tm50.json"), J(AN, "test_Tp50.json")
OM, OP = J(AN, "outcome_Tm50.json"), J(AN, "outcome_Tp50.json")
RC = J(AN, "recheck.json")
SD = J(AN, "sens_drop100000.json")
steps_an = rd(AN, "steps.txt").splitlines()
an_secs, an_ok = {}, len(steps_an) == len(AN_STEPS)
for s, want in zip(steps_an, AN_STEPS):
    sm = re.fullmatch(r"(.+): код (\d+), (\d+) с", s)
    if sm is None or sm.group(1) != want or sm.group(2) != "0":
        an_ok = False
    else:
        an_secs[want] = int(sm.group(3))
need(an_ok, "шаги задания разбора не те или не все с кодом 0: %s" % steps_an)
mach = rd(AN, "machine.txt").splitlines()
need(FROZEN_LINE in mach, "в machine.txt задания разбора нет суммы frozen.json из коммита регистрации")
m = re.search(r"GITHUB_SHA=([0-9a-f]{40}) GITHUB_RUN_ID=(\d+)", "\n".join(mach))
AN_SHA, AN_RUN = (m.group(1), int(m.group(2))) if m else (None, None)
if need(AN_SHA is not None, "в machine.txt задания разбора нет GITHUB_SHA"):
    need(AN_SHA != full and is_ancestor(full, AN_SHA), "задание разбора шло на коммите, который не идёт после регистрации")
AN_START = next((l.split(": ", 1)[1] for l in mach if l.startswith("начало: ")), None)
AN_END = next((l.split(": ", 1)[1] for l in mach if l.startswith("конец: ")), None)
need(AN_START is not None and AN_END is not None, "в machine.txt задания разбора нет времени начала или конца")
an_part_sums = {}
for l in mach:
    lm = re.fullmatch(r"([0-9a-f]{64})  .*gha_out/(orbit01_test_p[^/]+)/(runs_part\d+of\d+\.json)", l)
    if lm:
        an_part_sums[(lm.group(2), lm.group(3))] = lm.group(1)
need(not RC["mismatches"], "пересчёт вторым способом нашёл расхождения: %d" % len(RC["mismatches"]))
need(T["params"]["T"] == PN["T"], "порог разбора не равен порогу регистрации")
need(T["conditions"]["iso_l1"]["n"] == PN["n_seeds"], "число сидов разбора не равно числу регистрации")
need(T["input"]["runs"] == T["input"]["runs_planned"] == PN["runs"], "число прогонов разбора не равно плану")
need(T["input"]["files"] == PARTS, "число частей разбора не равно плану")
need(T["input"]["plan_sha256"] == [FZ["sha256"][REL + "/plan_test.json"]], "сумма плана в test.json не равна frozen.json")
need(T["input"]["core_sha256"] == [FZ["sha256"][REL + "/orbit_core.py"]], "сумма ядра в test.json не равна frozen.json")
need(SD["dropped_seed"] == PN["first_test_seed"], "чувствительность посчитана не без первого сида теста")
pc = re.search(r"файлов частей (\d+), .*расхождений (\d+)", rd(AN, "parts_check.txt"))
need(pc is not None and int(pc.group(1)) == PARTS and int(pc.group(2)) == 0, "сверка частей с регистрацией (parts_check.txt) не чистая")
rs = re.search(r"файлов: (\d+); с полем error: (\d+); без вывода: (\d+); другого вида: (\d+); с меткой сбоя задания: (\d+)", rd(AN, "raw_status.txt"))
RAW = [int(x) for x in rs.groups()] if rs else None
need(RAW is not None and RAW[0] == PARTS and RAW[1:] == [0, 0, 0, 0], "служебные поля частей (raw_status.txt) не чистые: %s" % RAW)
commits = T["input"]["commits"]
for c in commits:
    need(re.fullmatch(r"[0-9a-f]{40}", c) is not None and c != full and is_ancestor(full, c),
         "часть теста посчитана на коммите %s, который не идёт после регистрации" % c[:8])

# ---------- части счёта: журналы, суммы, имена (содержимое runs_part*.json не разбирается)
part_dirs = sorted(d for d in glob.glob(os.path.join(ROOT, "gha_out", "orbit01_test_p*")) if os.path.isdir(d))
failed_dirs = sorted(os.path.basename(d) for d in glob.glob(os.path.join(ROOT, "gha_out", "orbit01_test_failed_*")) if os.path.isdir(d))
part_secs, cpus, part_idx, part_names, part_shas, part_times = [], {}, [], [], set(), []
for d in part_dirs:
    base = os.path.basename(d)
    bm = re.fullmatch(r"orbit01_test_p(\d\d)(b?)", base)
    if not need(bm is not None, "папка вывода с неожиданным именем: %s" % base):
        continue
    idx = int(bm.group(1))
    files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, "runs_part*.json")))
    if not need(files == ["runs_part%dof%d.json" % (idx, PARTS)], "%s: файл части не тот: %s" % (base, files)):
        continue
    need(an_part_sums.get((base, files[0])) == sha_file(os.path.join(d, files[0])),
         "%s: сумма файла части не равна сумме, записанной заданием разбора" % base)
    st = rd(d, "steps.txt").splitlines()
    need(len(st) > 0 and st[0] == "сверка замороженных файлов: код 0", "%s: первая строка steps.txt не «сверка замороженных файлов: код 0»" % base)
    rm = re.fullmatch(r"run_orbit\.py test (\d+)/(\d+): код (\d+), (\d+) с", st[1]) if len(st) == 2 else None
    if need(rm is not None and int(rm.group(1)) == idx and int(rm.group(2)) == PARTS and rm.group(3) == "0",
            "%s: строка счёта в steps.txt не «код 0» своей части: %s" % (base, st[1:])):
        part_secs.append(int(rm.group(4)))
    fc = rd(d, "frozen_check.txt").splitlines()
    need(FROZEN_LINE in fc, "%s: в frozen_check.txt нет суммы frozen.json из коммита регистрации" % base)
    need(any(re.fullmatch(r"замороженных файлов %d; расхождений 0" % len(FZ["sha256"]), x) for x in fc),
         "%s: сверка замороженных файлов в frozen_check.txt не чистая" % base)
    pm = rd(d, "machine.txt").splitlines()
    for line in pm:
        if "Model name" in line:
            model = re.sub(r"\s+", " ", line.split(":", 1)[1]).strip()
            cpus[model] = cpus.get(model, 0) + 1
    sm = re.search(r"GITHUB_SHA=([0-9a-f]{40})", "\n".join(pm))
    if need(sm is not None, "%s: в machine.txt нет GITHUB_SHA" % base):
        part_shas.add(sm.group(1))
    part_times += [l.split(": ", 1)[1] for l in pm if l.startswith(("начало: ", "конец: "))]
    part_idx.append(idx)
    part_names.append(base)
need(sorted(part_idx) == list(range(PARTS)), "части счёта не 0…%d по одному разу: %s" % (PARTS - 1, sorted(part_idx)))
need(part_shas == set(commits), "коммиты частей в machine.txt не те, что записаны в файлах частей (test.json, поле input)")
need(sorted(an_part_sums) == sorted((b, "runs_part%dof%d.json" % (i, PARTS)) for b, i in zip(part_names, part_idx)),
     "задание разбора читало не тот набор файлов частей, что лежит в ветке")

# ---------- обёртки заданий: одна строка вызова (в список регистрации обёртки не входят)
wrappers = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "gha_par", "orbit01_test_*.sh")))
retry_wrappers, an_wrappers = [], []
for w in wrappers:
    body = [l.strip() for l in rd(ROOT, "gha_par", w).splitlines()]
    body = [l for l in body if l and not l.startswith("#") and l != "set -euo pipefail"]
    wm = re.fullmatch(r"orbit01_test_p(\d\d)(b?)\.sh", w)
    if wm:
        cm = CALL_PART.fullmatch(body[0]) if len(body) == 1 else None
        need(cm is not None and int(cm.group(1)) == int(wm.group(1)) and int(cm.group(2)) == PARTS,
             "обёртка %s: не одна строка вызова jobs/test_part.sh со своей частью: %s" % (w, body))
        if wm.group(2):
            retry_wrappers.append(w)
    elif w.startswith("orbit01_test_an"):
        need(body == [CALL_AN], "обёртка %s: не одна строка вызова jobs/test_an.sh: %s" % (w, body))
        an_wrappers.append(w)
    else:
        need(False, "обёртка с неожиданным именем: %s" % w)
need("orbit01_test_an.sh" in an_wrappers, "нет обёртки задания разбора gha_par/orbit01_test_an.sh")
need(sorted(w for w in wrappers if re.fullmatch(r"orbit01_test_p\d\d\.sh", w)) == ["orbit01_test_p%02d.sh" % i for i in range(PARTS)],
     "обёрток заданий счёта не %d" % PARTS)

# ---------- генератор отчёта: когда закоммичен относительно задания разбора
GEN = REL + "/make_report.py"
gen_commits = git("log", "--format=%H", "--", GEN).split()
gen_dirty = bool(git("status", "--porcelain", "--", GEN))
gen_before = [c for c in gen_commits if AN_SHA and is_ancestor(c, AN_SHA)]
gen_after = [c for c in gen_commits if c not in gen_before]
need(DRAFT or not gen_dirty, "генератор отчёта изменён и не закоммичен (для черновика — ключ --draft)")
LENS = J(H, "council_report.json") if os.path.exists(os.path.join(H, "council_report.json")) else None
need(DRAFT or LENS is not None, "нет council_report.json (оценка совета); для черновика — ключ --draft")
RCHK = J(H, "report_check.json") if os.path.exists(os.path.join(H, "report_check.json")) else None

# ---------- числа пилотов Б (make_pilot_numbers.py): строки таблиц PREREG с ними сходятся
PIL = J(H, "pilot_numbers.json") if os.path.exists(os.path.join(H, "pilot_numbers.json")) else None
ISO_PTS, DIAG_PTS = ["1/16", "1/4", "1/2", "1", "2", "4", "16"], ["1/16", "1/4", "1", "4", "16"]
if need(PIL is not None, "нет pilot_numbers.json (python3 %s/make_pilot_numbers.py)" % REL):
    for arm, pts in (("iso", ISO_PTS), ("diag", DIAG_PTS)):
        cells = []
        for r in PIL["pilots"]:
            need(len({r[arm][p]["n"] for p in pts}) == 1, "pilot_numbers.json: у %s в пилоте %s разное число сидов по точкам" % (arm, r["stage"]))
            cells.append("; ".join(str(r[arm][p]["solved"]) for p in pts) + " из %d" % r[arm][pts[0]]["n"])
        row = "| `%s` при λ = %s | %s |" % (arm, "; ".join(pts), " | ".join(cells))
        need(sum(1 for l in PREREG_LINES if l.strip() == row) == 1, "строка таблицы пилотов PREREG не сходится с pilot_numbers.json: %s" % row)
    for r in PIL["pilots"]:
        row = "| %d | %s | %s |" % (r["generations"], n(float(r["T"]), 0),
                                    " | ".join("%d из %d" % (r["iso"][p]["solved"], r["iso"][p]["n"]) for p in ("1/4", "1/2", "1", "2")))
        need(sum(1 for l in PREREG_LINES if l.strip() == row) == 1, "строка таблицы «скорость» PREREG не сходится с pilot_numbers.json: %s" % row)
    need([r["generations"] for r in PIL["pilots"]] == [1000, 500, PN["generations"]] and PIL["pilots"][2]["T"] == PN["T"],
         "pilot_numbers.json: бюджеты пилотов не 1000, 500 и бюджет теста или порог третьего не порог теста")

# ---------- пост-хок задание «края» (совет 89, п. K6; если есть): суммы, самопроверка
ED_DIR = os.path.join(ROOT, "gha_out", "orbit01_edges2")
ED = None
if os.path.exists(os.path.join(ED_DIR, "edges.json")):
    ED = J(ED_DIR, "edges.json")
    ed_sums = [l.split("  ", 1) for l in rd(ED_DIR, "machine.txt").splitlines() if re.match(r"[0-9a-f]{64}  ", l)]
    ed_sums = {os.path.basename(x[1]): x[0] for x in ed_sums}
    need(ed_sums.get("test.json") == sha_file(os.path.join(AN, "test.json")), "задание «края» читало не тот test.json, что лежит в ветке")
    need(ed_sums.get("posthoc_edges.py") == sha_file(os.path.join(H, "posthoc_edges.py")), "posthoc_edges.py в ветке не тот, которым шло задание «края»")
    need(ed_sums.get("analyze_orbit.py") == sha_file(os.path.join(H, "analyze_orbit.py")), "analyze_orbit.py в ветке не тот, которым шло задание «края»")
    need(ED["registered_reproduced"]["mismatches"] == 0 and ED["registered_reproduced"]["compared"] > 0
         and ED["selfcheck"]["passed"] == ED["selfcheck"]["total"], "самопроверка задания «края» не чистая")
    need(rd(ED_DIR, "frozen_check.txt").strip().endswith("расхождений 0"), "сверка замороженных файлов в задании «края» не чистая")

# ---------- пост-хок задание «хоть раз» (если есть): шаги, суммы, самопроверка
PH_DIR = os.path.join(ROOT, "gha_out", "orbit01_posthoc_ever")
PH, PH_SHA, PH_RUN = None, None, None
if os.path.isdir(PH_DIR):
    PH = J(PH_DIR, "posthoc_ever.json")
    ph_steps = rd(PH_DIR, "steps.txt").splitlines()
    need(len(ph_steps) == 2 and re.fullmatch(r"сверка замороженных файлов: код 0, \d+ с", ph_steps[0]) is not None
         and re.fullmatch(r"пост-хок: мера «хоть раз»: код 0, \d+ с", ph_steps[1]) is not None,
         "шаги пост-хок задания не те или не с кодом 0: %s" % ph_steps)
    ph_mach = rd(PH_DIR, "machine.txt").splitlines()
    need(FROZEN_LINE in ph_mach, "в machine.txt пост-хок задания нет суммы frozen.json из коммита регистрации")
    m = re.search(r"GITHUB_SHA=([0-9a-f]{40}) GITHUB_RUN_ID=(\d+)", "\n".join(ph_mach))
    PH_SHA, PH_RUN = (m.group(1), int(m.group(2))) if m else (None, None)
    if need(PH_SHA is not None and AN_SHA is not None, "в machine.txt пост-хок задания нет GITHUB_SHA"):
        need(PH_SHA != AN_SHA and is_ancestor(AN_SHA, PH_SHA), "пост-хок задание шло на коммите, который не идёт после задания разбора")
    ph_sums = {}
    for l in ph_mach:
        lm = re.fullmatch(r"([0-9a-f]{64})  (.+)", l)
        if lm:
            ph_sums[lm.group(2)] = lm.group(1)
    need([v for p, v in ph_sums.items() if p.endswith("gha_out/orbit01_test_an/test.json")] == [sha_file(os.path.join(AN, "test.json"))],
         "пост-хок задание читало не тот test.json, что лежит в ветке")
    ph_parts = {}
    for p, v in ph_sums.items():
        lm = re.fullmatch(r".*gha_out/(orbit01_test_p[^/]+)/(runs_part\d+of\d+\.json)", p)
        if lm:
            ph_parts[(lm.group(1), lm.group(2))] = v
    need(ph_parts == an_part_sums, "пост-хок задание читало не те файлы частей, что задание разбора")
    need([v for p, v in ph_sums.items() if p.endswith("/posthoc_ever.py")] == [sha_file(os.path.join(H, "posthoc_ever.py"))],
         "posthoc_ever.py в ветке не тот, которым шло пост-хок задание")
    need(PH["self_check"]["mismatches"] == [] and PH["self_check"]["compared"] > 0, "самопроверка пост-хок скрипта не чистая")
    need(PH["T"] == PN["T"] and PH["margin"] == PN["margin"] and PH["alpha_per_confirmatory"] == T["alpha_per_confirmatory"],
         "пост-хок задание шло с другим порогом, границей или уровнем")
    for k in T["checks"]["confirmatory"]:
        need(PH["checks"]["confirmatory"][k]["final"]["verdict"] == T["checks"]["confirmatory"][k]["verdict"],
             "пост-хок: ярлык %s по мере регистрации не равен ярлыку разбора" % k)
    for c in T["conditions"]:
        need(PH["conditions"][c]["final"] == T["conditions"][c]["solved"] and PH["conditions"][c]["ever_share"] == T["conditions"][c]["ever_solved_share"],
             "пост-хок: числа условия %s не равны числам разбора" % c)
if problems:
    stop(problems)

cs, ck = T["conditions"], T["checks"]
conf, sec = ck["confirmatory"], ck["secondary"]
g, lab = O["gates"], O["labels"]
N = PN["n_seeds"]
ALPHA = T["alpha_per_confirmatory"]
MARGIN = PN["margin"]
T_VAL = T["params"]["T"]
GENS = PN["generations"]
CHAIN = g["chain_ok"]
nums = {"note": "ORBIT-01: числа отчёта, которых нет в json раннера как есть; пишет make_report.py"}


def keep(name, v):
    nums[name] = v
    return v


def prereg_line(start):
    """Номер строки PREREG (в коммите регистрации), которая начинается заданными словами."""
    hits = [i for i, l in enumerate(PREREG_LINES, 1) if l.startswith(start)]
    assert len(hits) == 1, (start, hits)
    return hits[0]


LINE = {
    "measure": prereg_line("- **Мера в каждой записи называется полностью**"),
    "points": prereg_line("- **Утверждения — по точкам, по одному на проверку**"),
    DIFFERS: prereg_line("  - «различие» — новое утверждение «у [правила] с настройками из точки 1"),
    EQUIV: prereg_line("  - «эквивалентно» — новое утверждение «… в точке λ та же, что в точке 1"),
    SMALL: prereg_line("  - «различие меньше интересного» — запись исхода «отличие есть, но меньше 0,15»"),
    UNSET: prereg_line("  - «не установлено» — запись исхода, статус «гипотеза», без веса."),
    "diag": prereg_line("- **Записи о `diag` (K5, K6)**"),
    "K78": prereg_line("- **K7, K8 («слабее»):**"),
    "K34": prereg_line("- **K3, K4 (настройка заново):**"),
    "fail": prereg_line("- **Сбой цепочки** (V1–V3 или V5)"),
    "v4sign": prereg_line("  - **Знак у V4**"),
    "third": prereg_line("  - Машинное чтение (`outcome_orbit.py`) пишет ещё одну категорию"),
    "up": prereg_line("  - Чтение **«различие вверх»**"),
    "speed": prereg_line("- **Скорость, а не достижимость**"),
    "dip": prereg_line("- **Провал в точке настройки: два чтения**"),
    "retry": prereg_line("- **Сбой счёта и повтор части**"),
    "checks": prereg_line("  5. Отчёт — из `test.json` и `outcome.json` этого задания."),
    "final_def": prereg_line("- **Поиск.** Зеркальные пары:"),
    "solved_def": prereg_line("- **«Решено»** — итог прогона не ниже порога T."),
    "verdict_fn": prereg_line("- **Функция вердикта**"),
    "k78power": prereg_line("- K7 и K8 — разность разностей на шкале долей"),
    "n_rule": prereg_line("- **Число сидов — 400.**"),
    "look": prereg_line("  - Решение о повторе принимается до разбора"),
    "up_reason": prereg_line("  - «Различие вверх» исполняет гипотезу 03.12"),
    "expect": prereg_line("- **Чего ждать.**"),
    "cpu": prereg_line("- Побитовое совпадение счёта между раннерами"),
    "pilot_table": prereg_line("| `iso` при λ = 1/16; 1/4; 1/2; 1; 2; 4; 16 |"),
}
UP_REASON = "Рассуждение, из которого я ждал зависимости (вдали от точки настройки шаг в функции неудачен), знаком «вверх» не подтверждается."
UNSET_NOTE = "Исход «не установлено» опровержением не является."
FINAL_REASON = "выбор лучших по правде был бы отбором по правде"
assert UP_REASON in PREREG_LINES[LINE["up_reason"] - 1] and UNSET_NOTE in PREREG_LINES[LINE["expect"] - 1]
assert FINAL_REASON in PREREG_LINES[LINE["final_def"] - 1]
assert "Итог прогона — веса после последнего поколения" in PREREG_LINES[LINE["final_def"] - 1]
keep("prereg_lines", {k: v for k, v in LINE.items()})


def share(c):
    return "%d из %d" % (cs[c]["solved"], cs[c]["n"])


def ci(c):
    return "%s…%s" % (n(cs[c]["solved_ci95"][0], 4), n(cs[c]["solved_ci95"][1], 4))


# ---------- счёт: время
keep("part_seconds_min", min(part_secs)); keep("part_seconds_max", max(part_secs))
keep("part_minutes_min", round(min(part_secs) / 60.0, 1)); keep("part_minutes_max", round(max(part_secs) / 60.0, 1))
keep("runner_hours_total", round(sum(part_secs) / 3600.0, 2))
keep("analysis_seconds_total", sum(an_secs.values()))
keep("analysis_run_id", AN_RUN)
keep("parts_count", len(part_dirs)); keep("wrappers_count", len(wrappers)); keep("frozen_files", len(FZ["sha256"]))
keep("seed_last", PN["first_test_seed"] + N - 1)
keep("processors", cpus)
keep("references", {"ERRORS": [367, 369], "note": "номера записей journal/ERRORS.md, на которые ссылается текст отчёта"})

# ---------- V4: правило знака (PREREG §4)
V4_SIGN_OK = g["V4"]["diff"] is not None and g["V4"]["diff"] < 0
V4_PASS = bool(g["V4"]["ok"] and V4_SIGN_OK)
keep("V4_read_as_passed", V4_PASS)

# ---------- ветви правила реестра по точкам (PREREG §6), кодом
POINTS = [("K1", "iso", "λ = 4"), ("K2", "iso", "λ = 1/4"), ("K5", "diag", "λ = 4"), ("K6", "diag", "λ = 1/4")]
READ_KEY = {"iso": "iso (K1, K2)", "diag": "diag (K5, K6)"}
RULE_GEN = {"iso": "изотропного поиска", "diag": "поиска с покоординатной σ"}
SCOPE = "Маятник, сеть 3–16–16–1, поиск зеркальными парами без нормировки наград, сдвиг баланса слоёв в 4 раза, %d сидов." % N
MEASURE = "доля прогонов, дошедших до T = %s за %d поколений," % (n(float(T_VAL), 0), GENS)
MEASURE_DEF = ("Определение меры (PREREG, строки %d и %d): прогон «дошёл», если правда весов после последнего, %d-го, поколения не ниже T; "
               "прогон, который был не ниже T на записанном поколении и закончил ниже, дошедшим не считается." % (
                   LINE["final_def"], LINE["solved_def"], GENS))
LEVEL_PCT = keep("verdict_interval_level_percent", round(100.0 * (1.0 - 2.0 * ALPHA), 4))
FAMILY = int(round(T["params"]["alpha_family"] / ALPHA))
adapt = ck["adapt"]
DIAG_CAVEAT = ("Оговорка: покоординатная σ на этом бюджете почти не подстраивается (медиана показателя подстройки в тесте: "
               "λ = 1/4 — %s; λ = 4 — %s при полной подстройке 1), так что это запись о поиске с покоординатной записью σ "
               "при своих настройках, а не о подстроившейся σ." % (n(adapt["diag λ = 1/4"]["index_median"], 4), n(adapt["diag λ = 4"]["index_median"], 4)))


def numbers_of(k):
    r = conf[k]
    return "%s против %s, разность %s (интервал 95 %% %s…%s; p = %s)" % (
        share(r["spec"]["a"]), share(r["spec"]["b"]), sg(r["diff"], 4), sg(r["ci95"][0], 4), sg(r["ci95"][1], 4), pv(r["p_mcnemar_exact"]))


def tost_of(k):
    r = conf[k]
    return "интервал вердикта (уровень %s %%) %s…%s" % (n(LEVEL_PCT, 2), sg(r["ci_tost"][0], 4), sg(r["ci_tost"][1], 4))


def posthoc_sentence(k):
    """Пост-хок чтение меры «хоть раз» для записи реестра (если задание есть). Вердикта не меняет."""
    if PH is None:
        return ""
    c = PH["checks"]["confirmatory"][k]
    e = c["ever"]
    return (" Пост-хок, после данных (вердикта не меняет): по второму чтению меры — «хоть раз был не ниже T на записанном поколении» — "
            "ярлык %s: «%s» (разность %s, интервал вердикта %s…%s)." % (
                "тот же" if c["same_verdict"] else "другой", e["verdict"], sg(e["diff"], 4), sg(e["ci_tost"][0], 4), sg(e["ci_tost"][1], 4)))


def registry_point(k, arm, pt):
    """Ветвь правила реестра для одной проверки в одной точке: статус, вес, строка PREREG, текст записи."""
    if not CHAIN:
        return {"check": k, "branch": "сбой цепочки", "status": None, "weight": None, "line": LINE["fail"], "claim": None}
    l = lab[k]
    machine = O["reading"][READ_KEY[arm]]["by_point"][pt]
    subj = "%s с настройками из точки 1 %s в точке %s" % (RULE_GEN[arm], MEASURE, pt)   # «у …» ставит ветвь
    tail = posthoc_sentence(k) + " " + MEASURE_DEF + " " + SCOPE + (" " + DIAG_CAVEAT if arm == "diag" else "")
    side = "ниже" if l["diff"] < 0 else "выше"
    if l["label"] == DIFFERS:
        word = {"различие, доля решённых ниже": "ниже", "различие, доля решённых выше": "выше"}[machine]
        assert word == side, (k, l["diff"], machine)
        return {"check": k, "branch": "«различие»", "status": "подтверждено", "weight": PN["w_diff"], "weight_text": "+" + n(PN["w_diff"], 2),
                "line": LINE[DIFFERS], "direction": word,
                "claim": "У %s %s, чем в точке 1: %s. Первая проверка, повтора нет.%s" % (subj, word, numbers_of(k), tail)}
    if l["label"] == EQUIV:
        r = conf[k]
        low_side = r["ci_tost"][0] + MARGIN < MARGIN - r["ci_tost"][1]
        reserve = keep("reserve_to_margin_" + k, round(min(r["ci_tost"][0] + MARGIN, MARGIN - r["ci_tost"][1]), 4))
        text = ("У %s та же, что в точке 1, в пределах ±%s — по правилу эквивалентности: отличается не больше чем на %s; "
                "о равенстве долей запись не говорит. Числа: %s; %s; до границы %s остаётся %s.%s" % (
                    subj, n(MARGIN, 2), n(MARGIN, 2), numbers_of(k), tost_of(k), ("−" if low_side else "+") + n(MARGIN, 2), n(reserve, 4), tail))
        if V4_PASS:
            return {"check": k, "branch": "«эквивалентно»", "status": "разницы нет", "weight": PN["w_eq"], "weight_text": n(PN["w_eq"], 2),
                    "line": LINE[EQUIV], "claim": text}
        return {"check": k, "branch": "«эквивалентно», но положительный контроль V4 не пройден", "status": "запись исхода", "weight": None,
                "line": LINE[EQUIV], "claim": "Запись исхода (статус «разницы нет» не ставится: положительный контроль V4 не пройден). " + text}
    if l["label"] == SMALL:
        assert machine == "отличие есть (доля %s), но меньше интересного" % side, (k, machine)
        return {"check": k, "branch": "«различие меньше интересного»", "status": "гипотеза", "weight": None, "line": LINE[SMALL],
                "claim": "Запись исхода: отличие есть, но меньше %s. У %s %s, чем в точке 1: %s; %s.%s" % (
                    n(MARGIN, 2), subj, side, numbers_of(k), tost_of(k), tail)}
    assert l["label"] == UNSET and machine == UNSET, (k, l["label"], machine)
    return {"check": k, "branch": "«не установлено»", "status": "гипотеза", "weight": None, "line": LINE[UNSET],
            "claim": "Запись исхода: не установлено, отличается ли у %s от доли в точке 1: %s; %s. Уровень проверки %s (семья из %d). %s%s" % (
                subj, numbers_of(k), tost_of(k), n(ALPHA, 5), FAMILY, UNSET_NOTE[:-1] + " (PREREG, строка %d)." % LINE["expect"], tail)}


def council_tail(k):
    """Оговорки совета 89 к записям K1, K2 и K6; числа — из задания «края» и из разбора регистрации."""
    if ED is None:
        return ""
    if k == "K6":
        e = ED["checks"]["K6"]["T"]
        flips = [x for x in e["neighbors"] if x["verdict"] != lab["K6"]["label"]]
        return (" Хрупко: до смены ярлыка — %d прогон из %d (иной исход одного прогона меняет ярлык на «%s» в %d случаях из %d). "
                "Не читать как «`diag` не зависит от точки орбиты»: у K5 знак тот же, а ярлык «%s». Точность уровня у границы не проверялась." % (
                    e["fragility"]["runs_to_change"], conf["K6"]["n"], e["fragility"]["verdicts_after"][0], len(flips), len(e["neighbors"]), lab["K5"]["label"]))
    if k == "K2":
        return (" За бюджет %d поколений; настройки выбраны в точке 1 на 12 сидах; доля в точке 1 ниже, чем у соседних точек, и причина этого не проверялась. "
                "K1 и K2 сравнивают с одной и той же точкой 1: их веса не складываются." % GENS)
    return ""


REGS = [registry_point(*p) for p in POINTS]
for _r in REGS:
    if _r["claim"] is not None:
        _r["claim"] += council_tail(_r["check"])
keep("registry", REGS)


# ---------- ожидания после пилотов: исход кодом (правила — expectations_after_pilot.json)
def expectation_outcome(e):
    kind = e["rule"]["kind"]
    if kind in ("label_sign", "label_any", "label_is", "labels_stable") and not CHAIN:
        return None, "вердикты не выносятся: сбой цепочки"
    if kind == "label_sign":
        l = lab[e["rule"]["check"]]
        ok = l["label"] == DIFFERS and l["diff"] != 0 and (l["diff"] > 0) == (e["rule"]["sign"] > 0)
        return int(ok), "ярлык «%s», разность %s" % (l["label"], sg(l["diff"], 4))
    if kind == "label_any":
        l = lab[e["rule"]["check"]]
        return int(l["label"] == DIFFERS), "ярлык «%s», разность %s" % (l["label"], sg(l["diff"], 4))
    if kind == "label_is":
        l = lab[e["rule"]["check"]]
        return int(l["label"] == e["rule"]["label"]), "ярлык «%s», разность %s" % (l["label"], sg(l["diff"], 4))
    if kind == "secondary_diff_at_least":
        r = sec[e["rule"]["check"]]
        return int(r["diff"] >= e["rule"]["value"]), "разность %s при границе %s" % (sg(r["diff"], 4), n(e["rule"]["value"], 2))
    if kind == "gates_v2_v3":
        return int(g["V2"]["ok"] and g["V3"]["ok"]), "V2: p = %s; V3: p = %s" % (pv(g["V2"]["p"]), pv(g["V3"]["p"]))
    if kind == "twins_all":
        tw_ = T.get("twins", [])
        ok = len(tw_) == e["rule"]["pairs"] and all(t["identical"] == t["pairs"] and t["pairs"] > 0 for t in tw_)
        return int(ok), "; ".join("%s и %s: %d из %d" % (t["a"], t["b"], t["identical"], t["pairs"]) for t in tw_) or "близнецов в разборе нет"
    if kind == "share_between":
        v = cs[e["rule"]["cond"]]["solved_share"]
        return int(e["rule"]["lo"] <= v <= e["rule"]["hi"]), "доля %s" % n(v, 4)
    if kind == "labels_stable":
        same = all(OM["labels"][k]["label"] == lab[k]["label"] and OP["labels"][k]["label"] == lab[k]["label"] for k in e["rule"]["checks"])
        return int(same), "; ".join("%s: «%s» / «%s» / «%s»" % (k, OM["labels"][k]["label"], lab[k]["label"], OP["labels"][k]["label"])
                                    for k in e["rule"]["checks"]) + " (T − 50 / T / T + 50)"
    if kind == "parts_first_try":
        ok = not retry_wrappers and not failed_dirs and len(part_secs) == PARTS and RAW[1] == 0
        return int(ok), "заданий счёта %d, из них повторных %d; папок сбойных частей %d; частей с кодом 0 — %d; частей с полем error — %d" % (
            len(wrappers) - len(an_wrappers), len(retry_wrappers), len(failed_dirs), len(part_secs), RAW[1])
    raise ValueError(kind)


exp_rows = []
for e in EXP["expectations"]:
    o, why = expectation_outcome(e)
    exp_rows.append({"id": e["id"], "text": e["text"], "p": e["p"], "outcome": o, "basis": why, "brier": e.get("brier", True)})
keep("expectations", exp_rows)


def brier(rows):
    rows = [r for r in rows if r["outcome"] is not None]
    return (round(sum((r["p"] - r["outcome"]) ** 2 for r in rows) / len(rows), 4), len(rows)) if rows else (None, 0)


BR_E, N_E = brier([r for r in exp_rows if r["brier"]])
BR_E_ALL, N_E_ALL = brier(exp_rows)
DEPENDENT = ("С4", "С5")
BR_B_IND, N_B_IND = brier([r for r in O["bets"] if r["id"] not in DEPENDENT])
keep("expectations_brier_without_P7", BR_E); keep("expectations_brier_all_played", BR_E_ALL)
keep("expectations_played_without_P7", N_E); keep("expectations_played", N_E_ALL)
keep("bets_brier_without_C4_C5", BR_B_IND); keep("bets_played_without_C4_C5", N_B_IND)


# ---------- таблицы
def k_table(o, t):
    rows = ["| проверка | пара | дошли до T | разность | несогласных пар (a выше / b выше) | p | интервал 95 % | интервал вердикта | ярлык |",
            "|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(t["checks"]["confirmatory"]):
        r, l = t["checks"]["confirmatory"][k], o["labels"][k]
        if "diff" in r:
            rows.append("| %s | `%s` − `%s` | %d и %d из %d | %s | %d / %d | %s | %s…%s | %s…%s | %s |" % (
                k, r["spec"]["a"], r["spec"]["b"], t["conditions"][r["spec"]["a"]]["solved"], t["conditions"][r["spec"]["b"]]["solved"], r["n"],
                sg(r["diff"], 4), r["n10"], r["n01"], pv(r["p_mcnemar_exact"]), sg(r["ci95"][0], 4), sg(r["ci95"][1], 4),
                sg(r["ci_tost"][0], 4), sg(r["ci_tost"][1], 4), l["label"]))
        else:
            rows.append("| %s | (`%s` − `%s`) − (`%s` − `%s`) | — | %s | — | — | %s…%s | — | описание, без ярлыка |" % (
                k, r["spec"]["a1"], r["spec"]["b1"], r["spec"]["a2"], r["spec"]["b2"], sg(r["diff_of_diffs"], 4),
                sg(r["ci95"][0], 4), sg(r["ci95"][1], 4)))
    return "\n".join(rows)


def paired_table(block, names=None):
    rows = ["| сравнение | пара | дошли до T | разность | несогласных пар (a выше / b выше) | интервал 95 % |", "|---|---|---|---|---|---|"]
    for k in (names or sorted(block)):
        r = block[k]
        rows.append("| %s | `%s` − `%s` | %d и %d из %d | %s | %d / %d | %s…%s |" % (
            k, r["spec"]["a"], r["spec"]["b"], cs[r["spec"]["a"]]["solved"], cs[r["spec"]["b"]]["solved"], r["n"], sg(r["diff"], 4),
            r["n10"], r["n01"], sg(r["ci95"][0], 4), sg(r["ci95"][1], 4)))
    return "\n".join(rows)


def cond_table(conds):
    rows = ["| условие | дошли до T (итог) | доля | 95 % (Уилсон) | были не ниже T хоть на одном записанном поколении, доля | медиана итога | без числового итога | медиана сдвига ρ | медиана первого записанного поколения с правдой не ниже T (среди побывавших не ниже T) |",
            "|---|---|---|---|---|---|---|---|---|"]
    for c in conds:
        s = cs[c]
        rows.append("| `%s` | %s | %s | %s | %s | %s | %d | %s | %s |" % (
            c, share(c), n(s["solved_share"], 4), ci(c), n(s["ever_solved_share"], 4), n(s["final_median"], 1), s["diverged"],
            sg(s["drift_median"], 3) if s["drift_median"] is not None else "—",
            n(float(s["median_first_hit"]), 0) if s["median_first_hit"] is not None else "—"))
    return "\n".join(rows)


def shift_cell(o, k):
    l = o["labels"][k]
    return sg(l["diff"], 4) if l["descriptive"] else "%s (%s)" % (l["label"], sg(l["diff"], 4))


def shift_table():
    rows = ["| проверка | T − 50 (%s) | T (%s) | T + 50 (%s) |" % (n(float(TM["params"]["T"]), 0), n(float(T_VAL), 0), n(float(TP["params"]["T"]), 0)),
            "|---|---|---|---|"]
    for k in sorted(lab):
        rows.append("| %s | %s | %s | %s |" % (k, shift_cell(OM, k), shift_cell(O, k), shift_cell(OP, k)))
    return "\n".join(rows)


def seed_cell(group, name, r):
    if group == "confirmatory" and "diff_of_diffs" in r:
        return "разность разностей %s" % sg(r["diff_of_diffs"], 4)
    if group == "gates":
        return "p = %s — %s; разность %s; несогласных %d / %d" % (pv(r["p_mcnemar_exact"]), "пройден" if r["p_mcnemar_exact"] >= g[name]["alpha"] else "НЕ пройден",
                                                                 sg(r["diff"], 4), r["n10"], r["n01"])
    if group == "secondary":
        return "разность %s; несогласных %d / %d" % (sg(r["diff"], 4), r["n10"], r["n01"])
    if not CHAIN and group == "confirmatory":      # при сбое цепочки ярлыки K1–K8 не выносятся и не печатаются
        return "разность %s; несогласных %d / %d" % (sg(r["diff"], 4), r["n10"], r["n01"])
    return "«%s»; разность %s; несогласных %d / %d" % (r["verdict"], sg(r["diff"], 4), r["n10"], r["n01"])


def seed_table(groups):
    rows = ["| проверка | все %d сидов | без сида %d (%d сидов) |" % (N, SD["dropped_seed"], N - 1), "|---|---|---|"]
    for group in groups:
        for k in sorted(SD[group]):
            r = SD[group][k]
            rows.append("| %s | %s | %s |" % (k, seed_cell(group, k, r["all_seeds"]), seed_cell(group, k, r["without_seed"])))
    return "\n".join(rows)


def bets_table():
    rows = ["| № | ставка | вероятность | исход | основание |", "|---|---|---|---|---|"]
    for r in O["bets"]:
        rows.append("| %s | %s | %s | %s | %s |" % (
            r["id"], r["text"], n(r["p"], 2), "не разыгрывается" if r["outcome"] is None else ("сбылась" if r["outcome"] else "не сбылась"),
            ru_nums(r["basis"]) + ("; зависимая строка (близнец), в счёт Брайера таблицы калибровки не идёт" if r["id"] in DEPENDENT else "")
            + ("; по правилу знака V4 читается как не пройденный (§2), ставка по её записи («различие») сбылась"
               if r["id"] == "С9" and g["V4"]["ok"] and not V4_SIGN_OK else "")))
    return "\n".join(rows)


def exp_table():
    rows = ["| № | ожидание | вероятность | исход | основание |", "|---|---|---|---|---|"]
    for r in exp_rows:
        rows.append("| %s | %s | %s | %s | %s |" % (
            r["id"], r["text"], n(r["p"], 2), "не разыгрывается" if r["outcome"] is None else ("сбылось" if r["outcome"] else "не сбылось"),
            r["basis"] + ("" if r["brier"] else "; тождество кода, в счёт Брайера не идёт")))
    return "\n".join(rows)


def curve_table(conds):
    gens = cs[conds[0]]["curve_g"]
    rows = ["| условие | " + " | ".join("поколение %d" % x for x in gens) + " |", "|---|" + "---|" * len(gens)]
    for c in conds:
        rows.append("| `%s` | " % c + " | ".join(n(v, 4) for v in cs[c]["curve_solved_share"]) + " |")
    return "\n".join(rows)


def posthoc_table():
    """Те же проверки по двум чтениям меры (пост-хок задание). Ярлык K7, K8 не ставится."""
    rows = ["| проверка | по итогу (мера регистрации): дошли, разность, интервал вердикта | ярлык | «хоть раз»: были не ниже T, разность, несогласных пар, p, интервал вердикта | ярлык по второму чтению | ярлык тот же |",
            "|---|---|---|---|---|---|"]
    for group in ("confirmatory", "gates", "positive"):
        for k in sorted(PH["checks"][group]):
            c = PH["checks"][group][k]
            f, e = c["final"], c["ever"]
            if "diff_of_diffs" in f:
                rows.append("| %s | разность разностей %s | описание, без ярлыка | разность разностей %s (интервал 95 %% %s…%s) | описание, без ярлыка | — |" % (
                    k, sg(f["diff_of_diffs"], 4), sg(e["diff_of_diffs"], 4), sg(e["ci95"][0], 4), sg(e["ci95"][1], 4)))
                continue
            a, b = c["spec"]["a"], c["spec"]["b"]
            rows.append("| %s | %d и %d из %d; %s; %s…%s | %s | %d и %d из %d; %s; %d / %d; p = %s; %s…%s | %s | %s |" % (
                k, PH["conditions"][a]["final"], PH["conditions"][b]["final"], f["n"], sg(f["diff"], 4), sg(f["ci_tost"][0], 4), sg(f["ci_tost"][1], 4),
                f["verdict"], PH["conditions"][a]["ever"], PH["conditions"][b]["ever"], e["n"], sg(e["diff"], 4), e["n10"], e["n01"],
                pv(e["p_mcnemar_exact"]), sg(e["ci_tost"][0], 4), sg(e["ci_tost"][1], 4), e["verdict"], "да" if c["same_verdict"] else "**нет**"))
    return "\n".join(rows)


def council_section():
    if LENS is None:
        return ["## 11. Оценка совета", "Заседание ещё не прошло: это черновик для него."]
    L = LENS
    out = ["## 11. Оценка совета — заседание %d" % L["session"], "Стенограмма — `%s`." % L["transcript"],
           "- **Итог: %s**; голоса «за» — %d из %d. %s" % (L["status"], L["votes_for"], L["votes_total"], L["usage"])]
    out += ["- " + s for s in L.get("notes", [])]
    out += ["- По решению автора 29.11.2026 каждое «нужно» — критика, которую проверяют: вердикт, основание, что сделано.", "",
            "| № | «Нужно» совета | Вердикт и основание | Что сделано |", "|---|---|---|---|"]
    for i, r in enumerate(L["needs"], 1):
        out.append("| %s | %s | %s | %s |" % (r.get("no", i), r["need"], r["verdict"], r["done"]))
    return out


# ---------- чтения
def two_point_reading(arm):
    """Чтение гипотезы по двум точкам (PREREG §7; веса не несёт): категория машинного чтения словами правил."""
    v = O["reading"][READ_KEY[arm]]
    cat, pts = v["category"], v["points"]
    if cat.startswith("зависимость от точки орбиты подтверждена"):
        return "зависимость от точки орбиты подтверждена для %s (первая проверка): %s" % (
            " и ".join(pts), "; ".join("%s — %s" % (p, v["by_point"][p]) for p in pts))
    if cat.startswith("в обеих точках эквивалентно"):
        return ("в обеих точках «эквивалентно»: гипотеза зависимости в этом диапазоне опровергнута" if V4_PASS else
                "в обеих точках «эквивалентно», но положительный контроль V4 не пройден: как «разницы нет» не читается")
    if cat.startswith("в обеих точках отличие не больше интересного"):
        return "не установлено (уточнение машинного чтения, PREREG, строка %d: в обеих точках отличие не больше интересного; оно есть в %s)" % (
            LINE["third"], " и ".join(pts))
    assert cat == UNSET, cat
    return "чтение по двум точкам — не установлено (по точкам: %s)" % "; ".join("%s — %s" % kv for kv in sorted(v["by_point"].items()))


def sens_notes(k):
    """Что меняется у проверки при сдвиге порога и без первого сида (называется рядом с вердиктом, PREREG §5)."""
    out = []
    for o, name in ((OM, "T − 50"), (OP, "T + 50")):
        if o["labels"][k]["label"] != lab[k]["label"]:
            out.append("при %s ярлык другой: «%s» (разность %s)" % (name, o["labels"][k]["label"], sg(o["labels"][k]["diff"], 4)))
    r = SD["confirmatory"][k]
    if not r["same_verdict"]:
        out.append("без сида %d ярлык другой: «%s» (разность %s)" % (SD["dropped_seed"], r["without_seed"]["verdict"], sg(r["without_seed"]["diff"], 4)))
    return out


def point_bullet(reg, arm, pt):
    k = reg["check"]
    l = lab[k]
    s = "- **%s** (`%s`, %s против точки 1): **«%s»** — дошли до T %s; %s." % (k, arm, pt, l["label"], numbers_of(k), tost_of(k))
    if l["label"] == DIFFERS:
        s += " В точке %s доля %s." % (pt, reg["direction"])
    elif l["label"] == EQUIV:
        r = conf[k]
        s += " Интервал вердикта внутри ±%s; до границы %s остаётся %s (пересчёт)." % (
            n(MARGIN, 2), ("−" if r["ci_tost"][0] + MARGIN < MARGIN - r["ci_tost"][1] else "+") + n(MARGIN, 2), n(nums["reserve_to_margin_" + k], 4))
    elif l["label"] == UNSET:
        s += " На уровне %s нет ни «различия», ни «эквивалентно»; опровержением это не является (PREREG, строка %d)." % (n(ALPHA, 5), LINE["expect"])
    notes = sens_notes(k)
    s += " " + ("Чувствительность: " + "; ".join(notes) + "." if notes else "При T − 50, при T + 50 и без сида %d ярлык тот же." % SD["dropped_seed"])
    if PH is not None:
        c = PH["checks"]["confirmatory"][k]
        s += " Пост-хок, по второму чтению меры «хоть раз» (§4): ярлык %s." % ("тот же" if c["same_verdict"] else "**другой — «%s»**" % c["ever"]["verdict"])
    s += " В реестр: %s (PREREG, строка %d)." % (
        "статус «%s», %s" % (reg["status"], "вес %s бита" % reg["weight_text"] if reg["weight"] is not None else "без веса"), reg["line"])
    return s


ISO = ["iso_l0.0625", "iso_l0.25", "iso_l0.5", "iso_l1", "iso_l2", "iso_l4", "iso_l16"]
DIAG = ["diag_l0.0625", "diag_l0.25", "diag_l1", "diag_l4", "diag_l16"]
OTHER = ["smg_l1", "mult_l1", "norm_l1", "perm", "iso_bad", "tanh_l1", "tanh_flip", "isoR_l0.25", "isoR_l4"]
ident, dist = ck["identity"], ck["distinct"]
VERSIONS = rd(AN, "versions.txt").strip()
tw = T.get("twins", [])
rep = O.get("repeats", {})
dev_path = os.path.join(H, "DEVIATIONS.md")
DEV = rd(dev_path).strip() if os.path.exists(dev_path) else None
NOTES = J(H, "report_notes.json") if os.path.exists(os.path.join(H, "report_notes.json")) else None
VERDICT_KS = [k for k in sorted(lab) if not lab[k]["descriptive"]]
changed_at_shift = [k for k in VERDICT_KS if OM["labels"][k]["label"] != lab[k]["label"] or OP["labels"][k]["label"] != lab[k]["label"]]
changed_wo_seed = [k for k in VERDICT_KS if not SD["confirmatory"][k]["same_verdict"]]
sec_changed_wo_seed = sorted(k for k in SD["secondary"] if not SD["secondary"][k]["same_verdict"])
gates_wo_seed = {k: SD["gates"][k]["without_seed"]["p_mcnemar_exact"] >= g[k]["alpha"] for k in ("V2", "V3")}
keep("labels_changed_at_T_shift", changed_at_shift); keep("labels_changed_without_first_seed", changed_wo_seed)
up_points = [(r["check"], pt) for r, (_, arm, pt) in zip(REGS, POINTS) if r.get("direction") == "выше"]
weights = [(r["check"], r["weight_text"]) for r in REGS if r["weight"] is not None]

L = []
A = L.append
A("# REPORT-ORBIT-01 — точка орбиты масштаба и правило мутации: меняет ли успех поиска другая запись той же функции")
A("")
A("Сгенерировано `make_report.py`: текст — из скрипта, числа — из `gha_out/orbit01_test_an/` (разбор теста на раннере)%s. Руками не правится." % (
    " и `gha_out/orbit01_posthoc_ever/` (пост-хок пересчёт на раннере)" if PH is not None else "")
  + (" **ЧЕРНОВИК** (ключ `--draft`)." if DRAFT else ""))
A("")
A("**Регистрация:** коммит `%s` (%s UTC; `PREREG-ORBIT-01.md`, `frozen.json`). Счёт теста шёл на коммит%s %s, разбор — на коммите `%s`; все они идут после регистрации." % (
    full, REG_TIME, "е" if len(commits) == 1 else "ах", ", ".join("`%s`" % c[:8] for c in commits), AN_SHA[:8]))
A("**Слова автора (дословно, 07.12.2026):** «Да, делай КВ-1 и КВ-2». КВ-2 — этот опыт.")
A("")
A("## 1. Итог")
if CHAIN:
    v4_text = ("пройден: «%s», разность %s" % (g["V4"]["verdict"], sg(g["V4"]["diff"], 4)) if V4_PASS else
               ("**читается как НЕ пройденный**: ярлык «%s», но знак обратный — у заведомо плохой клетки доля выше (разность %s; PREREG, строка %d)" % (
                   g["V4"]["verdict"], sg(g["V4"]["diff"], 4), LINE["v4sign"]) if g["V4"]["ok"] else
                "**НЕ пройден**: ярлык «%s», разность %s" % (g["V4"]["verdict"], sg(g["V4"]["diff"], 4))))
    A("- **Цепочка:** контроли V1–V3 и V5 пройдены. Положительный контроль V4 — %s." % v4_text)
    for reg, (_, arm, pt) in zip(REGS, POINTS):
        A(point_bullet(reg, arm, pt))
    k78_signs = []
    for kk, ka, kb in (("K7", "K1", "K5"), ("K8", "K2", "K6")):
        da, db = conf[ka]["diff"], conf[kb]["diff"]
        k78_signs.append("%s — разности %s (`iso` %s, `diag` %s)" % (
            kk, "разного знака" if da * db < 0 else ("одного знака" if da * db > 0 else "с нулём у одного из правил"), sg(da, 4), sg(db, 4)))
    A("- **K3, K4** — %s. **K7, K8** — описание без ярлыка (правило мощности): разность разностей %s (интервал 95 %% %s…%s) и %s (%s…%s). Она со знаком: %s; при разностях разного знака она не говорит, у какого правила зависимость от точки орбиты слабее по величине." % (
        "повторяют K1 и K2 по построению (условия-близнецы)" if all((rep.get(k) or {}).get("repeats") for k in ("K3", "K4")) else
        "**близнецы совпали не на всех сидах: чтение отложено до выяснения причины** (§2)",
        sg(conf["K7"]["diff_of_diffs"], 4), sg(conf["K7"]["ci95"][0], 4), sg(conf["K7"]["ci95"][1], 4),
        sg(conf["K8"]["diff_of_diffs"], 4), sg(conf["K8"]["ci95"][0], 4), sg(conf["K8"]["ci95"][1], 4), "; ".join(k78_signs)))
    A("- **Гипотеза 03.12.2026 по двум точкам** (чтение из правил до данных; веса не несёт; у обоих правил — настройки из точки 1). `iso`: %s. `diag`: %s." % (
        two_point_reading("iso"), two_point_reading("diag")))
    if up_points:
        A("- **«Различие вверх»** (%s): в точке λ дошло больше прогонов, чем в точке 1. Это исполняет гипотезу 03.12.2026 в её записи («зависит») и не исполняет прогноз (а) правил 07.12 («вдали от точки настройки доля ниже»). Чтение «вверх» добавлено после пилота Б и до теста: по отношению к пилоту оно пост-хок, по отношению к тесту записано заранее (PREREG, строка %d). Там же записано (строка %d): «%s»" % (
            ", ".join("%s, %s" % kp for kp in up_points), LINE["up"], LINE["up_reason"], UP_REASON))
    dip_seen = sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0
    A("- **Точка 1 у `iso` и её соседи** (описание, без ярлыка): доля в точке 1 — %s (у контроля `perm` — %s), в точке 1/2 — %s, в точке 2 — %s, в точке 1/4 — %s. %s Проверки K1 и K2 сравнивают с этой точкой; два чтения провала (PREREG, строка %d) тест не различает (§5)." % (
        n(cs["iso_l1"]["solved_share"], 4), n(cs["perm"]["solved_share"], 4), n(cs["iso_l0.5"]["solved_share"], 4), n(cs["iso_l2"]["solved_share"], 4),
        n(cs["iso_l0.25"]["solved_share"], 4),
        "Интервалы 95 % разностей с точкой 1 у точек 2 и 1/2 (S1a, S1b) лежат выше нуля: в точке настройки доля ниже, чем у соседей, — как в пилоте Б." if dip_seen else
        "Интервал 95 % разности с точкой 1 у точки 2 или у точки 1/2 (S1a, S1b) содержит ноль или лежит ниже нуля.", LINE["dip"]))
    A("- **Вес опоры:** %s. Весь опыт — одна группа опор «ORBIT-01»; веса проверок не складываются: на утверждение — один вес от этого опыта. Итог по утверждению (база класса плюс вес группы) считает `tools/support_bits.py` после записи в реестр." % (
        "; ".join("%s — %s бита" % kw for kw in weights) if weights else "0 бит — ни одна из четырёх проверок не дала ветвь с весом"))
else:
    bad = O["reading"].get("failed_controls", [])
    A("- **СБОЙ ЦЕПОЧКИ:** не прошли контроли %s. Вердикты K1–K8 не выносятся; в реестр ничего не идёт (PREREG, строка %d). Сначала ищется причина." % (
        ", ".join(bad), LINE["fail"]))
    A("- **Вес опоры:** 0 бит (сбой цепочки).")
A("- **Область и мера.** %s Мера — %s по итогу прогона. %s Это первая проверка, повтора нет; объяснение различий не проверялось." % (
    SCOPE, MEASURE.rstrip(","), MEASURE_DEF))
LONG = PIL["pilots"][:2]
N_PIL = LONG[0]["iso"]["1"]["n"]
FULL_PTS = [p for p in ISO_PTS if all(r["iso"][p]["solved"] == r["iso"][p]["n"] for r in LONG)]
assert FULL_PTS == ["1/2", "1", "2"] and all(r[a][p]["n"] == N_PIL for r in LONG for a, pts in (("iso", ISO_PTS), ("diag", DIAG_PTS)) for p in pts), FULL_PTS


def pil(arm, pt):
    return " и ".join("%d" % r[arm][pt]["solved"] for r in LONG)


A("- **Скорость или достижимость.** На длинных бюджетах пилотов Б (по %d сидов вне теста; пороги свои: %s на %d поколений и %s на %d) у `iso` в точках %s дошли все %d из %d; в точке 1/4 — %s из %d; в точке 4 — %s из %d. У `diag`: в точке 1 — %s, в точке 1/4 — %s, в точке 4 — %s из %d (PREREG, строка %d; `pilot_numbers.json`). По этим числам «ниже» и «выше» на %d поколениях в точках 1/2, 1 и 2 читаются как «меньше» и «больше прогонов дошло за этот бюджет» (PREREG, строка %d). Оговорки: пороги у бюджетов разные, и сколько прогонов на длинном бюджете дошло бы до T = %s, эти числа не говорят; в точке 4 (K1, K5) длинные бюджеты потолка не дали, так что для K1 и K5 чтение «скорость, а не достижимость» этими числами не подкреплено. Сохраняется ли разность на длинном бюджете, тест не отвечает." % (
    N_PIL, n(float(LONG[0]["T"]), 0), LONG[0]["generations"], n(float(LONG[1]["T"]), 0), LONG[1]["generations"],
    ", ".join(FULL_PTS[:-1]) + " и " + FULL_PTS[-1], N_PIL, N_PIL, pil("iso", "1/4"), N_PIL, pil("iso", "4"), N_PIL,
    pil("diag", "1"), pil("diag", "1/4"), pil("diag", "4"), N_PIL, LINE["pilot_table"], GENS, LINE["speed"], n(float(T_VAL), 0)))
A("")
A(k_table(O, T))
A("")
A("Уровень каждой проверки %s (семья из %d, общий уровень %s); наименьший интересный эффект ±%s. Пара — два условия на одном сиде; «a выше» — число сидов, где до T дошло первое условие пары и не дошло второе. «Дошли до T» — по итогу прогона (определение — выше). Интервалы у пар — Agresti–Min для разности парных долей: к каждой из четырёх клеток прибавлено 0,5, так что центр интервала чуть ближе к нулю, чем разность (PREREG, строка %d; ссылка на метод — по памяти). Интервал вердикта — уровня %s %% (1 − 2·%s). У K7 и K8 интервал 95 %% — нормальное приближение (строка %d)." % (
    n(ALPHA, 5), FAMILY, n(T["params"]["alpha_family"], 2), n(MARGIN, 2), LINE["verdict_fn"], n(LEVEL_PCT, 2), n(ALPHA, 5), LINE["k78power"]))
A("")
A("## 2. Счёт, сверки с регистрацией, контроли")
A("- **Счёт.** %d прогонов из %d по плану, %d частей; сиды %d–%d. У каждой части код 0 и пустое поле `error` (`raw_status.txt`: файлов %d; с полем error %d; без вывода %d). Счёт шёл с %s по %s UTC; части — от %s до %s минут; всего %s часа счёта раннеров. Процессоры: %s." % (
    T["input"]["runs"], T["input"]["runs_planned"], T["input"]["files"], PN["first_test_seed"], nums["seed_last"], RAW[0], RAW[1], RAW[2],
    ts(min(part_times)), ts(max(part_times)), n(nums["part_minutes_min"], 1), n(nums["part_minutes_max"], 1), n(nums["runner_hours_total"], 2),
    "; ".join("%s — %d" % (k, v) for k, v in sorted(cpus.items()))))
A("- **Повторы частей.** %s" % (
    "Повторных заданий счёта и папок сбойных частей нет." if not retry_wrappers and not failed_dirs else
    "Повторные задания: %s; папки сбойных частей: %s. Правило повтора — PREREG, строка %d; запись — в §8." % (
        ", ".join(retry_wrappers) or "нет", ", ".join(failed_dirs) or "нет", LINE["retry"])))
A("- **Разбор** — задание `orbit01_test_an` (запуск %d; %s — %s UTC): %d шагов с кодом 0, %d с.%s Пересчёт вторым способом (numpy, scipy): сверено ключей — %d, расхождений — %d. %s" % (
    AN_RUN, ts(AN_START), ts(AN_END), len(steps_an), nums["analysis_seconds_total"],
    "" if an_wrappers == ["orbit01_test_an.sh"] else " **Заданий разбора больше одного: %s (§8).**" % ", ".join(an_wrappers),
    RC["compared"], len(RC["mismatches"]), VERSIONS[0].upper() + VERSIONS[1:] + "."))
A("- **Сверки отчёта с регистрацией** (PREREG, строка %d; делает этот скрипт, при любой несошедшейся отчёт не пишется):" % LINE["checks"])
A("  - сумма `frozen.json` в `machine.txt` задания разбора и в `frozen_check.txt` каждой из %d частей равна сумме из сообщения коммита регистрации (`%s…`);" % (len(part_dirs), FSUM[:12]))
A("  - суммы плана и ядра в `test.json` (поле `input`) равны суммам `frozen.json`; сверка частей (`parts_check.txt`): расхождений 0;")
A("  - обёрток `gha_par/orbit01_test_*.sh` — %d; в каждой одна строка вызова `jobs/test_part.sh` со своим номером части или `jobs/test_an.sh`;" % len(wrappers))
A("  - первая строка `steps.txt` каждой части — «сверка замороженных файлов: код 0»;")
A("  - сверх записанного: суммы sha256 файлов частей в ветке равны суммам, которые записало задание разбора; замороженные файлы в рабочей копии (%d) равны `frozen.json`; `PREREG-ORBIT-01.md`, `prereg_numbers.json`, `expectations_after_pilot.json` и `bets.json` — те же, что в коммите регистрации." % len(FZ["sha256"]))
A("- **Генератор отчёта** в список замороженных файлов не входит. %s" % (
    ("До задания разбора закоммичен: %s. " % ", ".join("`%s`" % c[:8] for c in reversed(gen_before)) if gen_before else "**До задания разбора закоммичен не был.** ")
    + ("После разбора правился: %s (что менялось — §8)." % ", ".join("`%s`" % c[:8] for c in reversed(gen_after)) if gen_after else "После разбора не правился.")
    + (" **В рабочей копии есть незакоммиченные правки (черновик).**" if gen_dirty else "")))
A("- **V1, точные тождества:** прошло %d сверок из %d; сверено пар %d из %d, совпало %d (хеш итоговых весов бит в бит, записанные кривые правды равны); пар с расходившимся прогоном %d." % (
    g["V1"]["passed"], g["V1"]["checks"], sum(r["compared"] for r in ident.values()), sum(r["pairs"] for r in ident.values()),
    sum(r["identical"] for r in ident.values()), sum(r["diverged_pairs"] for r in ident.values())))
A("- **V2:** `perm` против `iso_l1` — %s и %s, p = %s при пороге %s — %s. **V3:** `tanh_flip` против `tanh_l1` — %s и %s, p = %s — %s." % (
    share("perm"), share("iso_l1"), pv(g["V2"]["p"]), n(g["V2"]["alpha"], 2), "пройден" if g["V2"]["ok"] else "**НЕ пройден**",
    share("tanh_flip"), share("tanh_l1"), pv(g["V3"]["p"]), "пройден" if g["V3"]["ok"] else "**НЕ пройден**"))
A("- **V4:** `iso_bad` против `iso_l1` — %s и %s, разность %s, p = %s: ярлык «%s»; по правилу знака — %s." % (
    share("iso_bad"), share("iso_l1"), sg(g["V4"]["diff"], 4), pv(g["V4"]["p"]), g["V4"]["verdict"],
    "пройден (у заведомо плохой клетки доля ниже)" if V4_PASS else "**не пройден**"))
A("- **V5, условия разные:** %d из %d; сидов с равными записанными кривыми у пар K1, K2, K5, K6, V2, V3 — %d." % (
    g["V5"]["passed"], g["V5"]["checks"], sum(r["identical"] for r in dist.values())))
A("- **Близнецы:** %s." % ("; ".join("`%s` и `%s` — совпали %d из %d сидов" % (t["a"], t["b"], t["identical"], t["pairs"]) for t in tw)
                         + " (хеш итоговых весов бит в бит, записанные кривые равны)" if tw else "в разборе нет"))
A("")
A("## 3. Чтение исхода (машинное: `outcome_orbit.py`, правила записаны до данных)")
if CHAIN:
    for key in ("iso (K1, K2)", "diag (K5, K6)"):
        v = O["reading"][key]
        A("- **%s:** %s; по точкам: %s." % (key, v["category"], "; ".join("%s — %s" % kv for kv in v["by_point"].items())))
    A("- **настройка заново (K3, K4):** %s." % "; ".join("%s — %s" % kv for kv in O["reading"]["настройка заново (K3, K4)"].items()))
    A("- **iso против diag (K7, K8):** %s." % O["reading"]["iso против diag (K7, K8)"]["category"])
    if "оговорка V4" in O["reading"]:
        A("- **оговорка V4:** %s." % O["reading"]["оговорка V4"])
    if g["V4"]["ok"] and not V4_SIGN_OK:
        A("- **Правило знака V4** (PREREG, строка %d): машинное чтение знак не смотрит и V4 засчитало; у заведомо плохой клетки доля выше, поэтому V4 читается как не пройденный, и «эквивалентно» как «разницы нет» не читается." % LINE["v4sign"])
    A("- Слова «доля решённых» в машинном чтении значат «%s» (PREREG, строка %d). %s" % (MEASURE.rstrip(","), LINE["measure"], MEASURE_DEF))
else:
    A("- %s. Не прошли: %s." % (O["reading"]["status"], ", ".join(O["reading"].get("failed_controls", []))))
A("")
A("## 4. Чувствительность (описание; вердикты выносит разбор при T регистрации на всех сидах)")
A("**К порогу** (в скобках — разность; у K7 и K8 ярлыка нет):")
A("")
A(shift_table())
A("")
A("Контроли цепочки при T − 50 — %s; при T + 50 — %s. %s" % (
    "пройдены" if OM["gates"]["chain_ok"] else "**сбой**", "пройдены" if OP["gates"]["chain_ok"] else "**сбой**",
    ("Ярлык меняется при сдвиге порога у: %s." % ", ".join(changed_at_shift)) if changed_at_shift else
    "У проверок с ярлыком (K1–K6) ярлыки при T − 50 и при T + 50 те же, что при T."))
A("")
A("**К сиду %d** (до регистрации он считался заглушкой в 6 поколений — ERRORS № 367; те же проверки без него, `sens_seed.py`):" % SD["dropped_seed"])
A("")
A(seed_table(("confirmatory", "gates", "positive")))
A("")
A("%s Ворота без этого сида: V2 — %s, V3 — %s. У вторичных сравнений (S0–S4; их ярлык функции — не вердикт и не печатается) ярлык функции %s." % (
    ("Без сида %d ярлык меняется у: %s." % (SD["dropped_seed"], ", ".join(changed_wo_seed))) if changed_wo_seed else
    "У проверок с ярлыком (K1–K6) ярлык без сида %d тот же." % SD["dropped_seed"],
    "пройден" if gates_wo_seed["V2"] else "**не пройден**", "пройден" if gates_wo_seed["V3"] else "**не пройден**",
    ("меняется у: %s" % ", ".join(sec_changed_wo_seed)) if sec_changed_wo_seed else "без сида тот же у всех %d" % len(SD["secondary"])))
A("")
if PH is not None:
    ph_changed = [k for g_ in ("confirmatory", "gates", "positive") for k in sorted(PH["checks"][g_]) if not PH["checks"][g_][k]["same_verdict"]]
    ph_sec_changed = sorted(k for k in PH["checks"]["secondary"] if not PH["checks"]["secondary"][k]["same_verdict"])
    assert sorted(ph_changed + ph_sec_changed) == sorted(PH["verdict_changed"]), PH["verdict_changed"]
    A("**К чтению меры — пост-хок, после данных** (задание `orbit01_posthoc_ever`, запуск %d, коммит `%s`; `posthoc_ever.py` в список регистрации не входит). Мера регистрации считает итог: правда весов после поколения %d не ниже T; основание записано там же (PREREG, строка %d): «%s». Название меры в записях реестра — «дошедших до T за %d поколений» — допускает и второе чтение: «хоть раз был не ниже T на записанном поколении» (записаны поколения %s). Второе чтение равно мере «не ниже T лучшие по правде веса из записанных»: наибольшая из записей правды не ниже T тогда же, когда не ниже T хотя бы одна. Ниже — те же пары и та же функция вердикта по обоим чтениям. Вердикты опыта выносит разбор регистрации; эта таблица их не меняет." % (
        PH_RUN, PH_SHA[:8], GENS, LINE["final_def"], FINAL_REASON, GENS, ", ".join(str(x) for x in PH["recorded_generations"])))
    A("")
    A(posthoc_table())
    A("")
    A("Самопроверка скрипта: по мере регистрации он повторил числа разбора — сверено значений %d, расхождений %d. %s У вторичных сравнений (S0–S4; ярлык функции — не вердикт) ярлык функции %s. Прогонов, которые были не ниже T на записанном поколении и закончили ниже: %s." % (
        PH["self_check"]["compared"], len(PH["self_check"]["mismatches"]),
        ("По второму чтению ярлык другой у: %s." % "; ".join(
            "%s — «%s» вместо «%s» (интервал вердикта %s…%s при границе ±%s)" % (
                k, PH["checks"][g_][k]["ever"]["verdict"], PH["checks"][g_][k]["final"]["verdict"],
                sg(PH["checks"][g_][k]["ever"]["ci_tost"][0], 4), sg(PH["checks"][g_][k]["ever"]["ci_tost"][1], 4), n(MARGIN, 2))
            for g_ in ("confirmatory", "gates", "positive") for k in sorted(PH["checks"][g_]) if not PH["checks"][g_][k]["same_verdict"]))
        if ph_changed else "У проверок с ярлыком и у контролей V2–V4 ярлык по второму чтению тот же.",
        ("меняется у: %s" % ", ".join(ph_sec_changed)) if ph_sec_changed else "тот же у всех %d" % len(PH["checks"]["secondary"]),
        "; ".join("`%s` — %d из %d" % (c, PH["conditions"][c]["ever_not_final"], PH["conditions"][c]["n"])
                  for c in ("iso_l0.25", "iso_l1", "iso_l4", "diag_l0.25", "diag_l1", "diag_l4", "tanh_l1", "tanh_flip"))))
    A("")
if ED is not None:
    A("**К одному прогону и к способу счёта интервала — пост-хок, после данных** (решение совета 89; задание `orbit01_edges2`, `posthoc_edges.py`; вердиктов не меняет). Края — интервала вердикта, граница — ±%s." % n(MARGIN, 2))
    A("")
    A("| проверка | разбор | при T − 50 | при T + 50 | без сида %d | без поправки +0,5 | счётный способ | прогонов до смены ярлыка |" % SD["dropped_seed"])
    A("|---|---|---|---|---|---|---|---|")

    def edge(r):
        return "%s…%s, %s" % (sg(r["ci_tost"][0], 4), sg(r["ci_tost"][1], 4), r["verdict"])
    for k in VERDICT_KS:
        e = ED["checks"][k]
        A("| %s | %s | %s | %s | %s | %s | %s | %d → %s |" % (
            k, edge(e["T"]["registered"]), edge(e["T_minus_50"]["registered"]), edge(e["T_plus_50"]["registered"]), edge(e["without_seed"]["registered"]),
            edge(e["T"]["wald"]), edge(e["T"]["score"]), e["T"]["fragility"]["runs_to_change"], " или ".join(e["T"]["fragility"]["verdicts_after"])))
    A("")
    e = ED["checks"]["K6"]["T"]
    A("У K6 иной исход одного прогона: " + "; ".join("%d / %d — край %s, %s" % (x["n10"], x["n01"], sg(x["ci_tost"][0], 4), x["verdict"]) for x in e["neighbors"])
      + ". Граница ±0,149 ярлык K6 %s, граница ±0,148 — %s." % (
          "не меняет" if e["margin_shift"]["0.149"] == lab["K6"]["label"] else "меняет",
          "не меняет" if e["margin_shift"]["0.148"] == lab["K6"]["label"] else "меняет"))
    A("Поправка +0,5 сдвигает середину интервала к нулю, то есть к «эквивалентно» (`analyze_orbit.py`, строки 76–78); без неё нижний край K6 — %s, ярлык %s. Насколько точен уровень у самой границы, не проверялось." % (
        sg(e["wald"]["ci_tost"][0], 4), "тот же" if e["wald"]["verdict"] == lab["K6"]["label"] else "другой"))
    A("")
A("## 5. Описание без вердикта (интервалы 95 %; в реестр как утверждения не идёт)")
A("**Изотропный поиск по точкам орбиты** (настройки из точки 1):")
A("")
A(cond_table(ISO))
A("")
A("**Покоординатная σ по точкам орбиты:**")
A("")
A(cond_table(DIAG))
A("")
A("**Остальные условия:**")
A("")
A(cond_table(OTHER))
A("")
A("**Вторичные сравнения** (описание; ярлык не ставится):")
A("")
A(paired_table(sec))
A("")
A("**Те же сравнения без сида %d:**" % SD["dropped_seed"])
A("")
A(seed_table(("secondary",)))
A("")
A("**Доля прогонов с правдой не ниже T в записанном поколении** (не накопленная: прогон, опустившийся ниже T, в следующем записанном поколении не считается%s):" % (
    "; последний столбец равен доле по итогу" if all(cs[c]["curve_solved_share"][-1] == round(cs[c]["solved_share"], 4) for c in ISO + DIAG) else ""))
A("")
A(curve_table(ISO + DIAG))
A("")
A("**Подстройка покоординатной σ.** Показатель — разность величины «среднее ln σ входного слоя минус среднее ln σ выходного» в конце прогона между точкой λ и точкой 1 на том же сиде, делённая на 2·ln λ: 0 — σ за балансом точки не сдвинулась, 1 — сдвинулась полностью, меньше нуля — сдвиг в обратную сторону. По точкам: %s." % "; ".join(
    "%s — медиана %s (квартили %s и %s)" % (k, n(r["index_median"], 4), n(r["index_quartiles"][0], 4), n(r["index_quartiles"][2], 4))
    for k, r in sorted(adapt.items(), key=lambda kv: kv[1]["lam"])))
A("")
A("**Сдвиг баланса слоёв ρ за прогон** (знаковый тест): %s." % "; ".join(
    "`%s` — медиана %s, вниз %d, вверх %d, p = %s" % (c, sg(cs[c]["drift_median"], 3), cs[c]["drift_sign_test"]["neg"], cs[c]["drift_sign_test"]["pos"], pv(cs[c]["drift_sign_test"]["p"]))
    for c in ("iso_l0.25", "iso_l1", "iso_l4", "diag_l0.25", "diag_l1", "diag_l4") if cs[c]["drift_median"] is not None))
A("")
dip_seen = sec["S1a"]["ci95"][0] > 0 and sec["S1b"]["ci95"][0] > 0
A("**Точка настройки и её соседи у `iso`** (PREREG, строка %d: два чтения провала пилота в точке 1). В тесте: в точке 1 дошли %s (у контроля `perm` — %s), в точке 1/2 — %s, в точке 2 — %s, в точке 1/4 — %s; разность с точкой 1 у точки 2 — %s (интервал 95 %% %s…%s), у точки 1/2 — %s (%s…%s). Два чтения — «точка 1 особая по начальному состоянию сети» и «неудачный выбор настроек на 12 сидах» — тест не различает: объяснение не проверялось. Опыт, который разделил бы чтения, записан в опись как КВ-8 и ставится по слову автора. Условие снятия пункта из описи («если в тесте провала в точке 1 нет, пункт снимается», `docs/PROPOSALS_INVENTORY.md`) %s." % (
    LINE["dip"], share("iso_l1"), share("perm"), share("iso_l0.5"), share("iso_l2"), share("iso_l0.25"),
    sg(sec["S1a"]["diff"], 4), sg(sec["S1a"]["ci95"][0], 4), sg(sec["S1a"]["ci95"][1], 4),
    sg(sec["S1b"]["diff"], 4), sg(sec["S1b"]["ci95"][0], 4), sg(sec["S1b"]["ci95"][1], 4),
    "не выполнено: оба интервала лежат выше нуля (читать условие через два интервала 95 % решено после данных), пункт остаётся в описи" if dip_seen else
    "по этим двум интервалам не решается: хотя бы один из них содержит ноль или лежит ниже нуля"))
A("")
if PH is not None:
    fell = {c: PH["conditions"][c]["ever_not_final"] for c in DIAG + ISO}
    A("**Дошли и опустились** (описание, без объяснения; считано по %d записям правды, это оценка снизу): у `diag` прогонов, которые были не ниже T на записанном поколении и закончили ниже, — от %d до %d по пяти точкам, у `iso` — от %d до %d по семи. Мера «по итогу» смешивает достижение порога и удержание на нём." % (
        len(PH["recorded_generations"]), min(fell[c] for c in DIAG), max(fell[c] for c in DIAG), min(fell[c] for c in ISO), max(fell[c] for c in ISO)))
    A("")
diag_rows = [("λ = 1/16", sec["S1d"]), ("λ = 1/4", conf["K6"]), ("λ = 4", conf["K5"]), ("λ = 16", sec["S1c"])]
diag_neg = [pt for pt, r in diag_rows if r["diff"] < 0]
diag_excl = [pt for pt, r in diag_rows if r["ci95"][1] < 0 or r["ci95"][0] > 0]
A("**`diag` по четырём точкам орбиты** (описание; ярлыков K5 и K6 не меняет). Разность доли с точкой 1: %s. Знак отрицательный в %d точках из %d; интервал 95 %% не содержит нуля в точках: %s. Ярлык «эквивалентно» у K6 говорит «не дальше ±%s», а не «доли равны»." % (
    "; ".join("%s — %s (интервал 95 %% %s…%s)" % (pt, sg(r["diff"], 4), sg(r["ci95"][0], 4), sg(r["ci95"][1], 4)) for pt, r in diag_rows),
    len(diag_neg), len(diag_rows), ", ".join(diag_excl) if diag_excl else "таких нет", n(MARGIN, 2)))
A("")
A("## 6. Что идёт в реестр (ветви записаны в PREREG §6 до прогона; утверждения — по точкам, строка %d)" % LINE["points"])
if CHAIN:
    A("| проверка | ветвь правила | строка PREREG | статус | вес опоры |")
    A("|---|---|---|---|---|")
    for reg in REGS:
        A("| %s | %s | %d | %s | %s |" % (reg["check"], reg["branch"], reg["line"], reg["status"], "%s бита" % reg["weight_text"] if reg["weight"] is not None else "без веса"))
    A("")
    for reg in REGS:
        A("- **%s.** %s" % (reg["check"], reg["claim"]))
    A("- **K7, K8 («слабее»):** ярлыка нет (правило мощности), утверждение в реестр не ставится (PREREG, строка %d). **K3, K4:** отдельного утверждения нет (строка %d). Гипотеза 03.12.2026 утверждением в реестре не стоит; её чтение по двум точкам — в §1, без веса." % (LINE["K78"], LINE["K34"]))
    A("- Мера в каждой записи названа полностью (строка %d) и с определением «по итогу прогона»: само название допускает второе чтение («хоть раз был не ниже T»), по которому счёт другой (§4, §5). Записи о `diag` несут оговорку о подстройке σ (строка %d). %s" % (LINE["measure"], LINE["diag"],
        "Окончательные формулировки — после оценки совета (§11)." if DRAFT else
        "Оценка совета — в §11; в реестр записи идут этим текстом (`report_numbers.json`, поле `registry`)."))
else:
    A("Сбой цепочки: в реестр ничего не идёт (PREREG, строка %d)." % LINE["fail"])
A("")
A("## 7. Ставки и ожидания (моя калибровка)")
A("**Ставки до пилотов** (`bets.json`; исход считает `outcome_orbit.py`): разыграно %d из %d, Брайер по разыгранным %s; без зависимых строк С4 и С5 (пересчёт) — %s по %d ставкам." % (
    O["bets_played"], len(O["bets"]), n(O["bets_brier"], 4), n(BR_B_IND, 4), N_B_IND))
A("")
A(bets_table())
A("")
A("**Ожидания после пилотов** (PREREG §10; исход считает этот скрипт по правилам `expectations_after_pilot.json`): разыграно %d из %d; Брайер без П7 — %s по %d ожиданиям (с П7 — %s)." % (
    N_E_ALL, len(exp_rows), n(BR_E, 4), N_E, n(BR_E_ALL, 4)))
A("")
A(exp_table())
A("")
def calib(rows, tag):
    rows = [r for r in rows if r["outcome"] is not None]
    mp, hit = sum(r["p"] for r in rows) / len(rows), sum(r["outcome"] for r in rows) / len(rows)
    keep(tag + "_mean_p", round(mp, 4)); keep(tag + "_hit_share", round(hit, 4)); keep(tag + "_overconfidence", round(mp - hit, 4))
    return "средняя вероятность %s, доля сбывшихся %s, разность %s (строк %d)" % (n(round(mp, 4), 4), n(round(hit, 4), 4), sg(round(mp - hit, 4), 4), len(rows))


A("Оценщика в этом опыте нет: правду считает код на закрытом наборе начальных состояний, так что «незнание» и «самообман» здесь — о моих ставках. Мера незнания — счёт Брайера (выше). Самообман — средняя вероятность минус доля сбывшихся, как в `tools/self_calibration.py` (пересчёт): у ставок без С4 и С5 — %s; у ожиданий без П7 — %s. Знак «+» — уверенность выше доли сбывшихся. В таблицу калибровки (`journal/SELF_CALIBRATION.md`) исходы заносятся после оценки совета." % (
    calib([r for r in O["bets"] if r["id"] not in DEPENDENT], "bets_without_C4_C5"), calib([r for r in exp_rows if r["brier"]], "expectations_without_P7")))
A("")
A("## 8. Отклонения от PREREG и заметки")
auto_dev = []
if retry_wrappers or failed_dirs:
    auto_dev.append("Повтор сбойной части: задания %s; папки %s." % (", ".join(retry_wrappers) or "нет", ", ".join(failed_dirs) or "нет"))
if an_wrappers != ["orbit01_test_an.sh"]:
    auto_dev.append("Заданий разбора больше одного: %s (PREREG: «один раз»)." % ", ".join(an_wrappers))
if gen_after:
    auto_dev.append("Генератор отчёта правился после задания разбора: %s." % ", ".join("`%s`" % c[:8] for c in reversed(gen_after)))
if not gen_before:
    auto_dev.append("Генератор отчёта не был закоммичен до задания разбора.")
for s in auto_dev:
    A("- (найдено скриптом) " + s)
if DEV:
    A(DEV)
if not auto_dev and not DEV:
    A("Отклонений нет: порядок команд, файлы и правила — как в PREREG §12.")
if NOTES:
    A("")
    A("**Заметки** (`report_notes.json`; слова — руками, числа подставляет `make_notes.py` из json и git; у каждой — основание):")
    for s in NOTES["notes"]:
        A("- " + s)
if RCHK:
    A("")
    A("**Независимая проверка черновика** (`%s`; разбор находок — `report_check.json`, пишется руками). %s" % (RCHK["file"], RCHK["summary"]))
    A("")
    A("| № | Находка | Вердикт и основание | Что сделано |")
    A("|---|---|---|---|")
    for r in RCHK["findings"]:
        A("| %s | %s | %s | %s |" % (r["no"], r["finding"], r["verdict"], r["done"]))
A("")
A("## 9. Ограничения")
A("- Одна задача, одна сеть, один бюджет; перенос на другие задачи, сети и алгоритмы (ранговая нормировка наград, Adam поверх оценки градиента) не проверялся.")
A("- Бюджет %d поколений выбран правилом «пол и потолок». Чтение меры как скорости — с оговорками §1: пороги пилотов на длинных бюджетах свои, для точки 4 оно числами пилотов не подкреплено. Порог T выбран по пилоту Б правилом разрыва; чувствительность к T ± 50 — в §4, она покрывает окрестность порога, а не другие бюджеты." % GENS)
if PH is not None:
    A("- Мера — итог прогона (правда после последнего поколения). По второму чтению её названия («хоть раз был не ниже T на записанном поколении») %s (§4, пост-хок). Регистрация записала итог и назвала основание (строка %d): «%s»; второе чтение — мера по лучшим из записанных весов. Название меры для записей реестра (строка %d) этого различия не несёт: расхождение названия и определения — моя ошибка (ERRORS № 369). Второе чтение считано по %d записям правды (поколения %s), а не по каждому поколению: между записями правда не писалась. Разборы при T − 50, при T + 50 и без сида %d по второму чтению не делались." % (
        ("ярлык другой у: " + ", ".join(ph_changed)) if ph_changed else "ярлыки проверок те же", LINE["final_def"], FINAL_REASON, LINE["measure"], len(PH["recorded_generations"]),
        ", ".join(str(x) for x in PH["recorded_generations"]), SD["dropped_seed"]))
if PH is not None:   # поколения записей берутся из пост-хок разбора
    gens, c4, c1, cq = PH["recorded_generations"], cs["iso_l4"]["curve_solved_share"], cs["iso_l1"]["curve_solved_share"], cs["iso_l0.25"]["curve_solved_share"]
    lead = [g_ for g_, x, y in zip(gens, c4, cq) if x > y]
    lag = [g_ for g_, x, y in zip(gens, c4, cq) if x < y]
    gap = [x - y for x, y in zip(c4, c1)]
    top = max(range(len(gap)), key=lambda i: gap[i])
    A("- **Бюджет и ярлык K1.** Запас точки 4 перед точкой 1 у `iso` меняется по записям от %s (поколение %d) до %s (поколение %d); %s Ярлык K1 относится к бюджету %d; чувствительность к бюджету не считалась." % (
        sg(gap[top], 4), gens[top], sg(gap[-1], 4), gens[-1],
        "точка 4 впереди точки 1/4 в последний раз на поколении %d, а с поколения %d позади неё." % (lead[-1], min(g_ for g_ in lag if g_ > lead[-1]))
        if lead and [g_ for g_ in lag if g_ > lead[-1]] else "порядок точек 4 и 1/4 по записям не меняется.", GENS))
A("- Бюджет %d поколений и порог T выбраны по пилотам Б (сиды вне теста) до регистрации, правилами, записанными до этих пилотов." % GENS)
A("- Мутантов у `outcome_orbit.py` не считали: он читает ярлыки, которые ставит `analyze_orbit.py`. Сдвиг границы проверен у самого ярлыка (§4).")
A("- Мощность (PREREG, строка %d) считалась для базовых долей %s, эффекта ±%s и независимых исходов пары. В тесте доля в точке 1 — %s у `iso` и %s у `diag`; %s." % (
    LINE["n_rule"], "; ".join(n(b, 2) for b in PIL["power"]["bases"]), n(MARGIN, 2), n(cs["iso_l1"]["solved_share"], 4), n(cs["diag_l1"]["solved_share"], 4),
    "; ".join("у `%s` она %s" % (a, "внутри сетки баз" if min(PIL["power"]["bases"]) <= cs[c]["solved_share"] <= max(PIL["power"]["bases"]) else
                                 "вне сетки баз: для неё мощность не считалась") for a, c in (("iso", "iso_l1"), ("diag", "diag_l1")))))
A("- Побитовое совпадение счёта между раннерами с разными процессорами не выполняется (PREREG, строка %d); в тесте — процессоры %d моделей (§2). Пары одного сида считались в одной части, то есть на одной машине." % (LINE["cpu"], len(cpus)))
A("- Настройки выбраны на 12 сидах в точке 1 по среднему двугорбой меры; другой набор дал бы другие доли. В какую сторону отбор настроек и порога по той же мере смещает разности «точка λ минус точка 1», направление не проверялось.")
A("- Настройка заново выбрала те же настройки, что в точке 1: K3 и K4 повторяют K1 и K2, и вопрос «возвращает ли уровень настройка заново» тест не закрывает.")
A("- Покоординатная σ на этом бюджете почти не подстраивается (§5): K5 и K6 — о поиске с покоординатной записью σ при своих настройках; вопрос «снимает ли подстройка σ зависимость от точки орбиты» тест не закрывает. Вопрос «слабее ли зависимость у `diag`» остался описанием (K7, K8); разность разностей — со знаком и при разностях разного знака о «слабее по величине» не говорит (§1).")
A("- Сдвиг баланса в проверках с ярлыком — в 4 раза в каждую сторону; точки 1/16 и 16 — описание.")
A("- Сид %d до регистрации считался заглушкой в 6 поколений (ERRORS № 367); проверки без него — в §4." % SD["dropped_seed"])
A("- Мощность считалась на модели скрытой нормальной величины; насколько модель близка к настоящим исходам, не проверялось. Точный перебор проверяющего B дал уровень «эквивалентно» на границе немного выше номинала (PREREG §3); для веса взята наибольшая доля из таблицы раннера.")
A("- Пересчётом вторым способом не покрыты: интервалы Уилсона у долей, первое поколение с правдой не ниже T, кривые по поколениям, квартили показателя подстройки, шаг «без сида %d», разборы при T − 50 и при T + 50, чтение исхода и счёт ставок (`outcome_orbit.py`).%s" % (
    SD["dropped_seed"], " Что из этого пересчитала независимая проверка черновика — в §8." if RCHK else ""))
A("- Объяснение различий опыт не проверял: связь с шагом в функции — вывод, не проверен.")
A("")
A("## 10. Цена")
A("Счёт теста — %s часа раннеров GitHub Actions (%d частей по 4 процесса); разбор — %d с%s. Токены заседаний совета — в §11 этого отчёта и в PREREG §11. Свой расход на подготовку я не замерял." % (
    n(nums["runner_hours_total"], 2), len(part_dirs), nums["analysis_seconds_total"],
    "; пост-хок задание — %d с" % sum(int(re.fullmatch(r".+: код 0, (\d+) с", x).group(1)) for x in ph_steps) if PH is not None else ""))
A("")
L += council_section()
A("")
TEXT = "\n".join(L)

out = os.path.join(H, "REPORT-ORBIT-01.md")
with open(out, "w", encoding="utf-8") as f:
    f.write(TEXT)
with open(os.path.join(H, "report_numbers.json"), "w", encoding="utf-8") as f:
    json.dump(nums, f, ensure_ascii=False, indent=1)
print("REPORT-ORBIT-01.md: %d строк%s; цепочка %s; ветви реестра: %s" % (
    TEXT.count("\n"), " (черновик)" if DRAFT else "", "пройдена" if CHAIN else "СБОЙ",
    "; ".join("%s — %s" % (r["check"], r["branch"]) for r in REGS)))
