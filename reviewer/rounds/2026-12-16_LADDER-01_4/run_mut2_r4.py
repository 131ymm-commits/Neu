"""Проверяющий, LADDER-01 р4, второй заход: --selftest → мой патч (test_r4_patch.py) → test_ladder_read.py автора (только у выживших).
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_mut2_r4.py <снимок base> <рабочая папка> <out.json> <файл мутантов> <файл патча>"""
import json, os, shutil, subprocess, sys, importlib.util
from concurrent.futures import ThreadPoolExecutor
BASE, WORK, OUT, MFILE, PATCH = sys.argv[1:6]
spec = importlib.util.spec_from_file_location("mm", MFILE); mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
src = open(os.path.join(BASE, "ladder_read.py"), encoding="utf-8").read()
bad = [(i, src.count(o)) for i, o, n, k in mm.M if src.count(o) != 1]; print("мутантов:", len(mm.M), "; неприменимых:", bad)
if bad: sys.exit(1)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", TMPDIR=os.path.join(WORK, "tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True)
def prep(mid, old, new):
    d = os.path.join(WORK, mid); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "ladder_read.py"), "w", encoding="utf-8").write(src.replace(old, new))
    for f in ("tstat.py", "test_ladder_read.py"): shutil.copy(os.path.join(BASE, f), d)
    shutil.copy(PATCH, d); return d
def run(cmd, d, to):
    try:
        p = subprocess.run(cmd, cwd=d, env=ENV, capture_output=True, text=True, timeout=to)
        return {"rc": p.returncode, "fails": [ln[:90] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")], "err": p.stderr.strip().splitlines()[-1][:160] if p.returncode and p.stderr.strip() else ""}
    except subprocess.TimeoutExpired: return {"rc": "timeout", "fails": [], "err": ""}
dirs = {mid: prep(mid, o, n) for mid, o, n, k in mm.M}; res = {mid: {"kind": k} for mid, o, n, k in mm.M}
def stage(name, cmd, ids, to):
    with ThreadPoolExecutor(4) as ex:
        for mid, r in zip(ids, ex.map(lambda mid: run(cmd, dirs[mid], to), ids)): res[mid][name] = r
    alive = [m for m in ids if res[m][name]["rc"] == 0]; print(name, ": живы", len(alive), "из", len(ids), ":", alive, flush=True); return alive
a1 = stage("selftest", [sys.executable, "ladder_read.py", "--selftest"], list(dirs), 120)
a2 = stage("patch", [sys.executable, os.path.basename(PATCH), "."], a1, 900)
a3 = stage("test_read", [sys.executable, "test_ladder_read.py", "."], a2, 900)
json.dump({"n": len(dirs), "alive_selftest": a1, "alive_patch": a2, "alive_all": a3, "res": res}, open(OUT, "w"), ensure_ascii=False, indent=1)
