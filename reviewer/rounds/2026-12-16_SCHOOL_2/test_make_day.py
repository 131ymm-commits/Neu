"""Самопроверка генератора заданий учебного дня (docs/school/jobs/make_day.py). Независимый проверяющий, SCHOOL р2, патч.
Ставится рядом: docs/school/jobs/test_make_day.py; запуск из корня репозитория: python3 docs/school/jobs/test_make_day.py
Параметры дней 2 и 3 — из журнала школы и самих зарегистрированных заданий (строка 12, 21, 24), а не из генератора.
 G1. render дня 3 = шаблон с независимой подстановкой (в тесте), заголовок — номер дня, 3-я строка — пометка генератора;
 G2. запись дня 3 и --check с теми же параметрами — «совпадает», код 0 (сверка с зарегистрированными днями 2 и 3 — разовая, в раунде р2:
     после правки шаблона старые дни с ним расходиться и должны);
 G3. --check дня 3 с одним неверным параметром (каждый из шести) — код 1;
 G4. --check задания с правкой: строка самопроверки убрана, NOAH_FINAL убран, строка добавлена, последняя снята, задание обрезано
     (совпадающее начало короче), команда после пустой строки в конце, пробел в конце — код 1;
     правка только 3-й строки — код 0 (так задумано);
 G5. запись: gha_par/school_d07.sh (номер с нулём), содержимое = render, во 2-й строке «учебный день 7»;
 G6. отказы: не 7 параметров — код не 0; незаменённое место в шаблоне — отказ."""
import os, re, shutil, subprocess, sys, tempfile
ROOT = os.getcwd(); GEN = "docs/school/jobs/make_day.py"; TPL = "docs/school/jobs/school_day.sh"
D2 = ["2", "gha_out/school_d01/state", "gha_out/school_d01_v2/summary.json", "gha_out/kid6_grow/state", "1", "29:30", "155"]
D3 = ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", "gha_out/kid6_grow/state", "1", "29:30", "155"]
ok = True; FAILFAST = "--all" not in sys.argv


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:300]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sandbox():
    d = tempfile.mkdtemp(prefix="make_day_")
    for f in (GEN, TPL, "gha_par/school_d03.sh"):
        os.makedirs(os.path.join(d, os.path.dirname(f)), exist_ok=True); shutil.copy(os.path.join(ROOT, f), os.path.join(d, f))
    return d


def gen(d, *args):
    r = subprocess.run([sys.executable, GEN, *args], cwd=d, capture_output=True, text=True); return r.returncode, r.stdout + r.stderr


def render(d, args):
    code = "import sys; sys.path.insert(0, 'docs/school/jobs'); import make_day; sys.stdout.write(make_day.render(*sys.argv[1:]))"
    return subprocess.run([sys.executable, "-c", code, *args], cwd=d, capture_output=True, text=True, check=True).stdout


d = sandbox()
NOTE = "# Задание сделано из шаблона docs/school/jobs/school_day.sh (docs/school/jobs/make_day.py)."
tpl = open(os.path.join(d, TPL), encoding="utf-8").read().split("\n")
want = list(tpl); want[1] = want[1].replace("# Шаблон учебного дня школы Ноя", "# Школа Ноя, учебный день 3"); want[2] = NOTE; want = "\n".join(want)
for k, v in zip(("__PREV__", "__PREVSUM__", "__REF__", "__SUBJ__", "__GROWS__", "__MIN__"), D3[1:]): want = want.replace(k, v)   # порядок D3
got = render(d, D3)
check("G1. render дня 3 = шаблон с независимой подстановкой (заголовок — номер дня, строка 3 — пометка генератора, мест «__X__» нет)",
      got == want and not re.findall(r"__[A-Z]+__", got) and got.split("\n")[2] == NOTE, [i + 1 for i, (x, y) in enumerate(zip(got.split("\n"), want.split("\n"))) if x != y][:5])
os.remove(os.path.join(d, "gha_par/school_d03.sh")); rc, out = gen(d, *D3)
rc2, out2 = gen(d, "--check", *D3)
check("G2. запись дня 3 и --check с теми же параметрами — «совпадает», код 0", rc == 0 and rc2 == 0 and "совпадает с шаблоном" in out2 and "НЕ" not in out2, (rc, out, rc2, out2))
bad = {1: "gha_out/school_d01/state", 2: "gha_out/school_d01_v2/summary.json", 3: "gha_out/school_d02/state", 4: "2", 5: "29:31", 6: "150"}
res = {}
for i, v in bad.items():
    P = list(D3); P[i] = v; res[i] = gen(d, "--check", *P)[0]
check("G3. --check дня 3 с одним неверным параметром (PREV, PREVSUM, REF, SUBJ, GROWS, MIN) — код 1 у каждого", all(v == 1 for v in res.values()), res)
job = os.path.join(d, "gha_par/school_d03.sh"); orig = open(job, encoding="utf-8").read(); L = orig.split("\n")
edits = {"без самопроверки r1": "\n".join(L[:18] + L[20:]), "без NOAH_FINAL": orig.replace(" NOAH_FINAL=subject\n", "\n", 1),
         "лишняя строка": orig + "echo лишнее\n", "без последней строки": "\n".join(L[:-2] + L[-1:]),
         "обрезано в конце (без gzip)": "\n".join(L[:-2]), "команда после пустой строки в конце": orig + "\necho лишнее\n",
         "пробел в конце строки сводки": orig.replace('summary.txt"\n', 'summary.txt" \n', 1)}
res = {}
for k, t in edits.items():
    assert t != orig, k; open(job, "w", encoding="utf-8").write(t); res[k] = gen(d, "--check", *D3)[0]
L3 = list(L); L3[2] = "# другая пометка"; open(job, "w", encoding="utf-8").write("\n".join(L3)); res["только строка 3"] = gen(d, "--check", *D3)[0]
open(job, "w", encoding="utf-8").write(orig)
check("G4. --check: правки задания — код 1; правка только строки 3 — код 0",
      res == {"без самопроверки r1": 1, "без NOAH_FINAL": 1, "лишняя строка": 1, "без последней строки": 1, "обрезано в конце (без gzip)": 1,
              "команда после пустой строки в конце": 1, "пробел в конце строки сводки": 1, "только строка 3": 0}, res)
P7 = ["7", "gha_out/school_d06/state", "gha_out/school_d06/summary.json", "gha_out/school_d05/state", "2", "35:36", "150"]
rc, out = gen(d, *P7); f7 = os.path.join(d, "gha_par/school_d07.sh")
t7 = open(f7, encoding="utf-8").read() if os.path.exists(f7) else ""
check("G5. запись дня 7: gha_par/school_d07.sh, содержимое = render, «учебный день 7», параметры на месте",
      rc == 0 and t7 == render(d, P7) and "учебный день 7 " in t7.split("\n")[1] and "PREV=gha_out/school_d06/state; REF=gha_out/school_d05/state; PREVSUM=gha_out/school_d06/summary.json" in t7
      and "export NOAH_SUBJ=2 NOAH_GROWS=35:36 NOAH_FINAL=subject" in t7 and "$((150*60))" in t7 and "Бюджет жизни 150 минут" in t7, (rc, out))
rc6, _ = gen(d, *P7[:6])
tp = os.path.join(d, TPL); tt = open(tp, encoding="utf-8").read(); open(tp, "w", encoding="utf-8").write(tt + "# __XYZ__\n"); rcx, outx = gen(d, *P7)
open(tp, "w", encoding="utf-8").write(tt)
check("G6. отказы: шесть параметров — код не 0; незаменённое место в шаблоне — отказ", rc6 != 0 and rcx != 0 and "незаменённое" in outx, (rc6, rcx, outx[-200:]))
shutil.rmtree(d, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
