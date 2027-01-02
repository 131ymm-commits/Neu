"""Прогон мутантов проверяющего против самопроверок автора (kid/test_wdiary.py, kid/test_wsym.py).
Быстрый вариант test_wdiary: первая же неудача — выход 1 (то же правило «убит»: любой СБОЙ или падение, нет строки ИТОГ).
python3 run_mutants.py ID1 ID2 …   → дописывает results_r1.json"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE)
from mutants_r1 import M
TMP = os.path.join(HERE, "..", "_tmp", "mut"); os.makedirs(TMP, exist_ok=True)
FILES = ("kid2.py", "gru.py", "wsym.py", "wdiary.py", "subjects.py", "dup.py", "noah.py", "test_wdiary.py", "test_wsym.py")
RES = os.path.join(HERE, "results_r1.json")
res = json.load(open(RES)) if os.path.exists(RES) else {}
env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
def fast(src):  # check → выход при первой неудаче
    old = '    print(("ок   " if ok else "СБОЙ ") + name + (f" — {info}" if info else "")); (None if ok else FAILS.append(name))'
    assert src.count(old) == 1
    return src.replace(old, old + '\n    if not ok: print("ИТОГ: сбои — " + name); sys.exit(1)')
def run(d, script):
    t = time.time(); e = dict(env, TMPDIR=os.path.join(d, "tmp")); os.makedirs(e["TMPDIR"], exist_ok=True)
    try:
        p = subprocess.run([sys.executable, os.path.join(d, script)], capture_output=True, text=True, timeout=90, env=e, cwd=d)
        out = p.stdout.strip().splitlines(); rc = p.returncode
    except subprocess.TimeoutExpired:
        out, rc = ["TIMEOUT"], -9
    last = out[-1] if out else (p.stderr.strip().splitlines() or ["?"])[-1]
    fail = [l for l in out if l.startswith("СБОЙ") or l.startswith("ПРОВАЛ")]
    alive = rc == 0 and bool(out) and out[-1].startswith("ИТОГ: всё прошло")
    if not alive and not fail: fail = ["падение: " + ((p.stderr.strip().splitlines() or ["?"])[-1] if rc != -9 else "TIMEOUT")]
    return {"alive": alive, "rc": rc, "fail": fail[:2], "sec": round(time.time() - t, 2)}
ids = sys.argv[1:] or [m[0] for m in M]
for mid, f, old, new, what in M:
    if mid not in ids: continue
    d = os.path.join(TMP, mid); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for x in FILES: shutil.copy(os.path.join(ROOT, "kid", x), d)
    src = open(os.path.join(d, f), encoding="utf-8").read(); assert src.count(old) == 1, mid
    open(os.path.join(d, f), "w", encoding="utf-8").write(src.replace(old, new))
    t = open(os.path.join(d, "test_wdiary.py"), encoding="utf-8").read(); open(os.path.join(d, "test_wdiary_fast.py"), "w", encoding="utf-8").write(fast(t))
    r = {"file": f, "what": what, "wdiary": run(d, "test_wdiary_fast.py")}
    if f == "wsym.py": r["wsym"] = run(d, "test_wsym.py")
    r["alive_on_author"] = r["wdiary"]["alive"] and r.get("wsym", {"alive": True})["alive"]
    res[mid] = r
    print(mid, "ЖИВ" if r["alive_on_author"] else "убит", r["wdiary"]["fail"][:1], r.get("wsym", {}).get("fail", [])[:1], r["wdiary"]["sec"], flush=True)
    shutil.rmtree(os.path.join(d, "tmp"), ignore_errors=True)
json.dump(res, open(RES, "w"), ensure_ascii=False, indent=1)
