"""SCHOOL р3: мой патч самопроверки (test_school_r3.py, --all) — только на мутантах, живых на самопроверке задания дня.
Мутант готовит run_mutants3.make (код предмета через git show, копии данных в _tmp/mut). Пишет results_mine.jsonl: все «ПРОВАЛ» каждого.
python3 run_mine3.py [--procs 4] [--test kid/test_school_r3.py] ID ..."""
import json, os, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants3 as R
from mutants3 import M


def mine(m, test):
    d = R.make(m[0], m); env = dict(R.ENV, TMPDIR=os.path.join(d, "tmp")); t0 = time.time()
    if test != "kid/test_school_r3.py": shutil.copy(os.path.join(HERE, os.path.basename(test)), os.path.join(d, test))
    p = subprocess.run([sys.executable, test, "--all"], cwd=d, env=env, capture_output=True, text=True, timeout=900)
    fails = [l.strip()[:200] for l in p.stdout.splitlines() if l.startswith("ПРОВАЛ")]
    shutil.rmtree(d, ignore_errors=True)
    return {"id": m[0], "file": m[1], "note": m[4], "test": test, "rc": p.returncode, "status": "killed" if p.returncode != 0 else "alive",
            "fails": fails, "sec": round(time.time() - t0, 1), "err": p.stderr[-300:] if p.returncode not in (0, 1) else ""}


if __name__ == "__main__":
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 4
    test = sys.argv[sys.argv.index("--test") + 1] if "--test" in sys.argv else "kid/test_school_r3.py"
    ids = [a for a in sys.argv[1:] if re.fullmatch(r"[A-Z]+\d+[a-z]?", a)]
    todo = [m for m in M if m[0] in ids]
    out = os.path.join(HERE, "results_mine.jsonl")
    with ThreadPoolExecutor(procs) as ex:
        for r in ex.map(lambda m: mine(m, test), todo):
            open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(r["id"], r["status"], r["sec"], "|", "; ".join(f[:90] for f in r["fails"]), flush=True)
