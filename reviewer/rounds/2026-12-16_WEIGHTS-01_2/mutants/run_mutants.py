"""Раннер мутантов р2: копия kid/ (ссылки) с мутированным wdiary.py, самопроверки автора по очереди до первого сбоя.
python3 run_mutants.py [ids…] — вывод results_r2.json рядом. Счёт — 4 потока, таймаут теста 150 с."""
import json, os, subprocess, sys, time, shutil
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE); from mutants_r2 import M
TMP = os.path.join(HERE, "..", "_tmp", "mut"); os.makedirs(TMP, exist_ok=True)
TESTS = ["test_wdiary_r2.py", "test_wdiary_r1.py", "test_wdiary.py", "test_wsym.py"]
SRC = open(os.path.join(ROOT, "kid/wdiary.py"), encoding="utf-8").read()
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
def prep(mid, old, new):
    d = os.path.join(TMP, mid); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for f in os.listdir(os.path.join(ROOT, "kid")):
        if f in ("wdiary.py", "__pycache__"): continue
        os.symlink(os.path.join(ROOT, "kid", f), os.path.join(d, f))
    src = SRC if old is None else SRC.replace(old, new, 1)
    if old is not None: assert SRC.count(old) == 1 and src != SRC, mid
    open(os.path.join(d, "wdiary.py"), "w", encoding="utf-8").write(src)
    t = os.path.join(d, "_t"); os.makedirs(t); return d, t
def one(m):
    mid, old, new = m; d, t = prep(mid, old, new); res = {"id": mid, "killed_by": None, "info": "", "sec": {}}
    for tf in TESTS:
        s = time.time()
        try:
            p = subprocess.run([sys.executable, os.path.join(d, tf)], cwd=ROOT, env=dict(ENV, TMPDIR=t), capture_output=True, text=True, timeout=150)
            out = p.stdout + p.stderr; ok = "ИТОГ: всё прошло" in p.stdout
        except subprocess.TimeoutExpired:
            out, ok = "TIMEOUT", False
        res["sec"][tf] = round(time.time() - s, 1)
        if not ok:
            fails = [l for l in out.splitlines() if l.startswith("СБОЙ")]
            res["killed_by"] = tf; res["info"] = (" | ".join(fails[:3]) if fails else out.strip().splitlines()[-1] if out.strip() else "пусто")[:400]
            break
    shutil.rmtree(d, ignore_errors=True)
    return res
if __name__ == "__main__":
    want = sys.argv[1:]
    todo = [("ORIG", None, None)] + [m for m in M if not want or m[0] in want]
    out = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(one, todo):
            out[r["id"]] = r; print(r["id"], r["killed_by"] or "ЖИВ", r["info"][:150], flush=True)
            json.dump(out, open(os.path.join(HERE, "results_r2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
