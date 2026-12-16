"""Проверяющий, LADDER-01 р4: моя проверка (патч) на папках мутантов, уже подготовленных run_mut_r4.py (там мутант ladder_read.py и копии с коммита).
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 run_patch_r4.py <рабочая папка мутантов> <файл проверки> <out.json> ID,ID,..."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
WORK, TEST, OUT, IDS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(",")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", TMPDIR=os.path.join(WORK, "tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True); nm = os.path.basename(TEST)
def run(mid):
    d = os.path.join(WORK, mid); shutil.copy(TEST, d)
    try:
        p = subprocess.run([sys.executable, nm, "."], cwd=d, env=ENV, capture_output=True, text=True, timeout=900)
        return mid, {"rc": p.returncode, "fails": [ln[:100] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")],
                     "err": p.stderr.strip().splitlines()[-1][:160] if p.returncode and p.stderr.strip() else ""}
    except subprocess.TimeoutExpired: return mid, {"rc": "timeout", "fails": [], "err": ""}
with ThreadPoolExecutor(4) as ex: res = dict(ex.map(run, IDS))
alive = [m for m in IDS if res[m]["rc"] == 0]
print("моя проверка: живы", len(alive), "из", len(IDS), ":", alive)
json.dump({"test": nm, "ids": IDS, "alive": alive, "res": res}, open(OUT, "w"), ensure_ascii=False, indent=1)
