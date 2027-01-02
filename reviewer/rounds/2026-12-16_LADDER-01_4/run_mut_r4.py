"""Проверяющий, LADDER-01 р4: раннер мутантов kid/ladder_read.py против самопроверки автора.
Шаг А — `ladder_read.py --selftest` (2 с); шаг Б — только у выживших — `test_ladder_read.py <папка>` (≈2,2 мин одним потоком).
Каждый мутант — в своей папке (копии tstat.py и test_ladder_read.py с коммита), живую kid/ не трогает. TMPDIR — своя папка.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_mut_r4.py <снимок base> <рабочая папка> <out.json> [--list] [--only ID,ID] [--extra-test файл]
--extra-test — дополнительно гонять мою проверку (патч) у тех, кто жив на самопроверке автора."""
import json, os, subprocess, sys, shutil, importlib.util
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
BASE, WORK, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
args = sys.argv[4:]; LIST = "--list" in args
ONLY = args[args.index("--only") + 1].split(",") if "--only" in args else None
EXTRA = args[args.index("--extra-test") + 1] if "--extra-test" in args else None
MFILE = args[args.index("--mutants") + 1] if "--mutants" in args else os.path.join(HERE, "mutants_r4.py")
spec = importlib.util.spec_from_file_location("mm", MFILE); mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
src = open(os.path.join(BASE, "ladder_read.py"), encoding="utf-8").read()
bad = [(i, src.count(o)) for i, o, n, k in mm.M if src.count(o) != 1]
print("мутантов:", len(mm.M), "; неприменимых (не ровно одно вхождение):", bad)
if bad: sys.exit(1)
assert len({i for i, *_ in mm.M}) == len(mm.M), "повтор ID"
if LIST: sys.exit(0)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", TMPDIR=os.path.join(WORK, "tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True)


def prep(mid, old, new):
    d = os.path.join(WORK, mid); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "ladder_read.py"), "w", encoding="utf-8").write(src.replace(old, new))
    for f in ("tstat.py", "test_ladder_read.py"): shutil.copy(os.path.join(BASE, f), d)
    return d


def run(cmd, d, to):
    try:
        p = subprocess.run(cmd, cwd=d, env=ENV, capture_output=True, text=True, timeout=to)
        fails = [ln[:90] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")]
        return {"rc": p.returncode, "fails": fails, "err": p.stderr.strip().splitlines()[-1][:160] if p.returncode and p.stderr.strip() else ""}
    except subprocess.TimeoutExpired:
        return {"rc": "timeout", "fails": [], "err": ""}


todo = [m for m in mm.M if ONLY is None or m[0] in ONLY]
dirs = {mid: prep(mid, o, n) for mid, o, n, k in todo}
res = {mid: {"kind": k} for mid, o, n, k in todo}
with ThreadPoolExecutor(4) as ex:
    for mid, r in zip(dirs, ex.map(lambda mid: run([sys.executable, "ladder_read.py", "--selftest"], dirs[mid], 120), dirs)):
        res[mid]["selftest"] = r
alive_a = [mid for mid in dirs if res[mid]["selftest"]["rc"] == 0]
print("шаг А (--selftest): живы", len(alive_a), "из", len(dirs), ":", alive_a, flush=True)
with ThreadPoolExecutor(4) as ex:
    for mid, r in zip(alive_a, ex.map(lambda mid: run([sys.executable, "test_ladder_read.py", "."], dirs[mid], 900), alive_a)):
        res[mid]["test_read"] = r
alive = [mid for mid in alive_a if res[mid]["test_read"]["rc"] == 0]
print("шаг Б (test_ladder_read.py): живы", len(alive), ":", alive, flush=True)
if EXTRA:
    for mid in alive: shutil.copy(EXTRA, dirs[mid])
    nm = os.path.basename(EXTRA)
    with ThreadPoolExecutor(4) as ex:
        for mid, r in zip(alive, ex.map(lambda mid: run([sys.executable, nm, "."], dirs[mid], 900), alive)):
            res[mid]["extra"] = r
    print("моя проверка:", {mid: res[mid]["extra"]["rc"] for mid in alive})
json.dump({"n": len(dirs), "alive_selftest": alive_a, "alive_author": alive, "res": res}, open(OUT, "w"), ensure_ascii=False, indent=1)
