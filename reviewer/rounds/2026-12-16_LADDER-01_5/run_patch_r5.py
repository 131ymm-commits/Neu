"""Проверяющий, LADDER-01 р5: мой патч test_read_r5.py против всех мутантов, живых после самопроверки и r4 (без ожидания test_ladder_read).
Модуль мутанта читается из work/<ID>/ (ничего туда не пишется), TMPDIR — своя папка. Выход — results_patch.json."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.path.join(HERE, sys.argv[1]); OUT = os.path.join(HERE, sys.argv[2]); ids = sys.argv[3].split(",")
TEST = os.path.join(HERE, sys.argv[4] if len(sys.argv) > 4 else "test_read_r5.py")
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", TMPDIR=os.path.join(HERE, "work_patch_tmp"))
os.makedirs(ENV["TMPDIR"], exist_ok=True)
def run(mid):
    try:
        p = subprocess.run([sys.executable, TEST, os.path.join(WORK, mid)], cwd=ENV["TMPDIR"], env=ENV, capture_output=True, text=True, timeout=900)
        return mid, {"rc": p.returncode, "fails": [ln[:90] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")],
                     "err": p.stderr.strip().splitlines()[-1][:200] if p.returncode and p.stderr.strip() else ""}
    except subprocess.TimeoutExpired: return mid, {"rc": "timeout", "fails": [], "err": ""}
with ThreadPoolExecutor(3) as ex: res = dict(ex.map(run, ids))
alive = [m for m in ids if res[m]["rc"] == 0]
print("патч: живы", len(alive), "из", len(ids), alive)
json.dump({"test": os.path.basename(TEST), "ids": ids, "alive": alive, "res": res}, open(OUT, "w"), ensure_ascii=False, indent=1)
