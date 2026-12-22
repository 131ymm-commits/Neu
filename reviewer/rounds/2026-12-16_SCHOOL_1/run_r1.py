"""Мутанты, живые на самопроверке автора: (1) моя самопроверка test_noah_r1.py до первого провала; (2) независимая проверка поведения probe.py.
python3 run_r1.py selfcheck|probe --procs N id ...   — результаты: results_r1_selfcheck.jsonl / results_probe.jsonl"""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM
from mutants import M
MD = {m[0]: m for m in M}; SP = "/tmp/claude-0/s/165575337334/scratchpad"
BASE = json.load(open(os.path.join(SP, "probe_base2.json")))
TOP = {"N01", "N02", "N03", "N04", "N06", "N07", "N08"}


def parts(m):
    if m[1] == "kid/school_read.py": return ["P5"]
    if m[1] == "kid/subjects.py": return ["P6", "P1", "P5"]
    return ["P1", "P2", "P3", "P4", "P7"] + (["P5"] if m[0] in TOP else [])


def selfcheck(mid):
    m = MD[mid]; d = RM.make("r1_" + mid, m); shutil.copy(os.path.join(HERE, "test_noah_r1.py"), os.path.join(d, "kid", "test_noah_r1.py"))
    r = RM.run_test(d, "kid/test_noah_r1.py", timeout=900); r.update(id=mid, file=m[1]); shutil.rmtree(d, ignore_errors=True); return r


def probe(mid):
    m = MD[mid]; d = RM.make("pr_" + mid, m); ps = parts(m)
    p = subprocess.run([sys.executable, os.path.join(HERE, "probe.py"), d, os.path.join(SP, "fix"), ",".join(ps)], capture_output=True, text=True, timeout=1800,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    try: got = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception: got = {"probe_error": p.stderr[-300:]}
    diff = sorted(k for k in got if got.get(k) != BASE.get(k))
    shutil.rmtree(d, ignore_errors=True)
    return {"id": mid, "file": m[1], "parts": ps, "diff": diff, "detail": {k: got.get(k) for k in diff}}


if __name__ == "__main__":
    mode = sys.argv[1]; procs = int(sys.argv[sys.argv.index("--procs") + 1]); ids = [a for a in sys.argv[2:] if a != "--procs" and not a.isdigit()]
    fn, out = {"selfcheck": (selfcheck, "results_r1_selfcheck.jsonl"), "selfcheck3": (selfcheck, "results_r1_selfcheck_v3.jsonl"), "selfcheck4": (selfcheck, "results_r1_selfcheck_v4.jsonl"), "probe": (probe, "results_probe.jsonl")}[mode]  # selfcheck3/4 — повторы версий v3 (H на KID_DAY 320) и v4 (+G2) самопроверки
    with ThreadPoolExecutor(procs) as ex, open(os.path.join(HERE, out), "a") as fo:
        for r in ex.map(fn, ids):
            fo.write(json.dumps(r, ensure_ascii=False) + "\n"); fo.flush(); print(r["id"], r.get("status", r.get("diff")), flush=True)
