"""Положительный контроль к патчу patch_school_day_retry.diff (SCHOOL р3): повтор учебного дня под тем же именем после частичного прогона.
CLAUDE.md: «повтор — после коммита результатов или под другим именем»; под другим именем --chain день не примет (номер — из имени папки).
Шаг «Коммит результатов» коммитит частичный вывод, в том числе $ST/log.jsonl (его удаляет только последняя строка шаблона) и
log.jsonl.gz. Стенд: шаблон дня с заглушками команд (как E8 в test_school_r3.py), в папке дня — следы прошлого прогона.
Ждём: задание проходит, days.txt — «450 из 450», в log.jsonl.gz — ровно 450 строк. До патча — ПРОВАЛ, после — проходит.
Запуск из корня: python3 kid/test_school_retry_r3.py"""
import gzip, os, shutil, stat, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T = tempfile.mkdtemp(prefix="school_retry_"); BIN = os.path.join(T, "bin")
os.makedirs(BIN); os.makedirs(os.path.join(T, "kid"))
for rel in ("docs/school/jobs/make_day.py", "docs/school/jobs/school_day.sh"):
    os.makedirs(os.path.dirname(os.path.join(T, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(T, rel))
P = ["5", "gha_out/school_d04/state", "gha_out/school_d04/summary.json", "gha_out/kid6_grow/state", "2", "29:30,35:30", "120"]
code = "import sys; sys.path.insert(0, 'docs/school/jobs'); import make_day; sys.stdout.write(make_day.render(*sys.argv[1:]))"
open(os.path.join(T, "job.sh"), "w").write(subprocess.run([sys.executable, "-c", code, *P], cwd=T, capture_output=True, text=True, check=True).stdout)
SHIM = r"""#!/bin/bash
case "$1" in
  -c) echo "numpy 0 python 0"; exit 0;;
  noah.py) for i in $(seq 1 450); do echo "{}" >> "$4/log.jsonl"; done; cp "$4/log.jsonl" "$3/log.jsonl"; exit 0;;   # как noah.py: open(logp, "a"), copy в out
  kid/school_read.py) a=("$@"); for i in "${!a[@]}"; do if [ "${a[$i]}" = "--json" ]; then echo "{}" > "${a[$((i+1))]}"; fi; done; exit 0;;
  *) echo "ИТОГ: всё прошло"; exit 0;;
esac
"""
for nm, body in (("python3", SHIM), ("pip", "#!/bin/bash\nexit 0\n"), ("lscpu", "#!/bin/bash\necho 'Model name: стенд'\n"), ("git", "#!/bin/bash\necho 0\n")):
    p = os.path.join(BIN, nm); open(p, "w").write(body); os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
for d in ("gha_out/school_d04/state", "gha_out/kid6_grow/state"):
    os.makedirs(os.path.join(T, d)); open(os.path.join(T, d, "state.npz"), "w").write("x"); open(os.path.join(T, d, "meta.json"), "w").write("{}")
O = os.path.join(T, "gha_out/school_d05"); os.makedirs(os.path.join(O, "state"))
open(os.path.join(O, "state", "log.jsonl"), "w").write("{}\n" * 3)            # след упавшего прогона: 3 дня жизни в $ST
with gzip.open(os.path.join(O, "log.jsonl.gz"), "wt") as g: g.write("{}\n" * 3)  # и сжатый журнал прошлого прогона
r = subprocess.run(["bash", "job.sh", "gha_out/school_d05"], cwd=T, env={"PATH": BIN + ":/usr/bin:/bin", "HOME": T, "LANG": "C.UTF-8"},
                   capture_output=True, text=True, timeout=120)
days = open(os.path.join(O, "days.txt")).read().strip() if os.path.exists(os.path.join(O, "days.txt")) else None
n = len(gzip.open(os.path.join(O, "log.jsonl.gz"), "rt").read().splitlines()) if os.path.exists(os.path.join(O, "log.jsonl.gz")) else None
ok = r.returncode == 0 and days == "дней жизни 450 из 450: полный учебный день" and n == 450
print(("OK  " if ok else "ПРОВАЛ ") + "R1. повтор дня под тем же именем: задание проходит, days.txt «450 из 450», в log.jsonl.gz 450 строк",
      f"[код {r.returncode}; days.txt: {days}; строк в log.jsonl.gz: {n}; {r.stderr.strip()[-200:]}]")
shutil.rmtree(T, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
