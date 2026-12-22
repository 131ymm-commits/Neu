"""Проверяющий, LADDER-01 р5: раннер мутантов kid/ladder_read.py против самопроверки в составе сводного задания
(`ladder_read.py --selftest`, `test_ladder_read.py`, `test_ladder_read_r4.py`). Каждый мутант — в своей папке (копии tstat.py и
обеих проверок с головы), живую kid/ не трогает. TMPDIR — своя папка. Порядок: самопроверка (≈2 с) → r4 (≈20 с) → test_ladder_read (≈2,5 мин).
--tlr-all: test_ladder_read и у тех, кого убила только r4 (узнать, видит ли их проверка автора без моей r4).
--extra-test ФАЙЛ: моя проверка (патч) у живых на самопроверке.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_mut_r5.py <папка kid> <рабочая папка> <out.json> [--list] [--only ID,ID] [--tlr-all] [--extra-test файл]"""
import json, os, subprocess, sys, shutil, importlib.util
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
BASE, WORK, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
args = sys.argv[4:]; LIST = "--list" in args; TLR_ALL = "--tlr-all" in args
ONLY = args[args.index("--only") + 1].split(",") if "--only" in args else None
EXTRA = args[args.index("--extra-test") + 1] if "--extra-test" in args else None
MFILE = args[args.index("--mutants") + 1] if "--mutants" in args else os.path.join(HERE, "mutants_r5.py")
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
    for f in ("tstat.py", "test_ladder_read.py", "test_ladder_read_r4.py"): shutil.copy(os.path.join(BASE, f), d)
    return d


def run(cmd, d, to):
    try:
        p = subprocess.run(cmd, cwd=d, env=ENV, capture_output=True, text=True, timeout=to)
        fails = [ln[:100] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")]
        return {"rc": p.returncode, "fails": fails, "err": p.stderr.strip().splitlines()[-1][:200] if p.returncode and p.stderr.strip() else ""}
    except subprocess.TimeoutExpired:
        return {"rc": "timeout", "fails": [], "err": ""}


def stage(name, ids, cmd, to):
    with ThreadPoolExecutor(4) as ex:
        for mid, r in zip(ids, ex.map(lambda mid: run(cmd, dirs[mid], to), ids)): res[mid][name] = r
    alive_ = [mid for mid in ids if res[mid][name]["rc"] == 0]
    print(f"{name}: живы {len(alive_)} из {len(ids)}: {alive_}", flush=True); return alive_


todo = [m for m in mm.M if ONLY is None or m[0] in ONLY]
dirs = {mid: prep(mid, o, n) for mid, o, n, k in todo}
res = {mid: {"kind": k} for mid, o, n, k in todo}
py = sys.executable
a1 = stage("selftest", list(dirs), [py, "ladder_read.py", "--selftest"], 300)
a2 = stage("r4", a1, [py, "test_ladder_read_r4.py", "."], 900)
a3 = stage("tlr", a2, [py, "test_ladder_read.py", "."], 1500)
only_r4 = [mid for mid in a1 if mid not in a2]
if TLR_ALL and only_r4: stage("tlr", only_r4, [py, "test_ladder_read.py", "."], 1500)
if EXTRA and a3:
    for mid in a3: shutil.copy(EXTRA, dirs[mid])
    stage("extra", a3, [py, os.path.basename(EXTRA), "."], 1500)
json.dump({"n": len(dirs), "alive_selftest": a1, "alive_selftest_r4": a2, "alive_author": a3, "killed_only_by_r4": only_r4, "res": res},
          open(OUT, "w"), ensure_ascii=False, indent=1)
