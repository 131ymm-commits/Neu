"""Проверяющий, LADDER-01 р5: раннер мутантов kid/ladder_hidden_check.py против проверки автора (kid/test_ladder_hidden_check.py) и моей
(test_hid_r5.py, если передана). Каждый мутант — в своей папке: копии ladder.py (TASK), ladder_hidden_check.py (мутант), проверок; живую kid/ не трогает.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_mut_hid_r5.py <папка kid> <рабочая папка> <out.json> [--extra-test файл]"""
import json, os, shutil, subprocess, sys, importlib.util
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); BASE, WORK, OUT = sys.argv[1:4]; args = sys.argv[4:]
EXTRA = args[args.index("--extra-test") + 1] if "--extra-test" in args else None
spec = importlib.util.spec_from_file_location("mh", os.path.join(HERE, "mutants_hid_r5.py")); mh = importlib.util.module_from_spec(spec); spec.loader.exec_module(mh)
src = open(os.path.join(BASE, "ladder_hidden_check.py"), encoding="utf-8").read(); bad = [(i, src.count(o)) for i, o, n, k in mh.M if src.count(o) != 1]
print("мутантов:", len(mh.M), "; неприменимых:", bad)
if bad: sys.exit(1)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", TMPDIR=os.path.join(WORK, "tmp")); os.makedirs(ENV["TMPDIR"], exist_ok=True)
NEED = [f for f in os.listdir(BASE) if f.endswith(".py") and f in ("ladder.py", "kid2.py", "gru.py", "tstat.py", "test_ladder_hidden_check.py")]
def prep(mid, o, n):
    d = os.path.join(WORK, mid); os.makedirs(d, exist_ok=True)
    for f in NEED: shutil.copy(os.path.join(BASE, f), d)
    open(os.path.join(d, "ladder_hidden_check.py"), "w", encoding="utf-8").write(src.replace(o, n) if o else src)
    if EXTRA: shutil.copy(EXTRA, d)
    return d
def run(cmd, d):
    p = subprocess.run(cmd, cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
    return {"rc": p.returncode, "fails": [ln[:110] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")], "err": p.stderr.strip().splitlines()[-1][:160] if p.returncode and p.stderr.strip() else ""}
todo = [("ORIG", "", "", "исходный код")] + list(mh.M); dirs = {m[0]: prep(*m[:3]) for m in todo}; res = {m[0]: {"kind": m[3]} for m in todo}
with ThreadPoolExecutor(4) as ex:
    for mid, r in zip(dirs, ex.map(lambda mid: run([sys.executable, "test_ladder_hidden_check.py"], dirs[mid]), dirs)): res[mid]["author"] = r
    if EXTRA:
        for mid, r in zip(dirs, ex.map(lambda mid: run([sys.executable, os.path.basename(EXTRA), "."], dirs[mid]), dirs)): res[mid]["mine"] = r
alive = [m for m in dirs if m != "ORIG" and res[m]["author"]["rc"] == 0]
print("исходный код: автор", res["ORIG"]["author"]["rc"], "; моя", res["ORIG"].get("mine", {}).get("rc"))
print("живы на проверке автора:", len(alive), "из", len(todo) - 1, alive)
if EXTRA: print("живы на моей:", [m for m in dirs if m != "ORIG" and res[m]["mine"]["rc"] == 0])
json.dump({"alive_author": alive, "res": res}, open(OUT, "w"), ensure_ascii=False, indent=1)
