import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
WORK, IDS, OUT = sys.argv[1], sys.argv[2].split(","), sys.argv[3]
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", TMPDIR=os.path.join(WORK, "tmp"))
def run(mid):
    p = subprocess.run([sys.executable, "test_ladder_read.py", "."], cwd=os.path.join(WORK, mid), env=ENV, capture_output=True, text=True, timeout=900)
    return mid, {"rc": p.returncode, "fails": [ln[:90] for ln in p.stdout.splitlines() if ln.startswith("ПРОВАЛ")]}
with ThreadPoolExecutor(4) as ex: res = dict(ex.map(run, IDS))
json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1); print({m: r["rc"] for m, r in res.items()})
