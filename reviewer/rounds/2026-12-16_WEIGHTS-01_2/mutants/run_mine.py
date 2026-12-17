"""Мой патч (test_wdiary_r2_reviewer.py) против мутантов: python3 run_mine.py [ids…] (по умолчанию — живые на самопроверках автора)."""
import json, os, subprocess, sys, shutil
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM
TEST = os.path.join(HERE, "..", "test_wdiary_r2_reviewer.py")
def one(m):
    mid, old, new = m; d, t = RM.prep(mid + "_mine", old, new)
    try:
        p = subprocess.run([sys.executable, TEST], cwd=RM.ROOT, env=dict(RM.ENV, TMPDIR=t, WDIARY_DIR=d), capture_output=True, text=True, timeout=150)
        out = p.stdout + p.stderr; ok = "ИТОГ: всё прошло" in p.stdout
    except subprocess.TimeoutExpired:
        out, ok = "TIMEOUT", False
    shutil.rmtree(d, ignore_errors=True)
    fl = [l for l in out.splitlines() if l.startswith("СБОЙ")]
    return {"id": mid, "killed": not ok, "info": (" | ".join(fl[:2]) if fl else (out.strip().splitlines() or ["пусто"])[-1])[:300]}
if __name__ == "__main__":
    res = json.load(open(os.path.join(HERE, "results_r2.json")))
    want = sys.argv[1:] or [k for k, v in res.items() if v["killed_by"] is None and k != "ORIG"]
    todo = [("ORIG", None, None)] + [m for m in RM.M if m[0] in want]
    out = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(one, todo):
            out[r["id"]] = r; print(r["id"], "убит" if r["killed"] else "ЖИВ", r["info"][:140], flush=True)
    json.dump(out, open(os.path.join(HERE, "results_mine.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
