"""Раннер мутантов FMM-01 р4: копия fmm/ (ссылки) с мутированным escape.py; самопроверка автора fmm/test_escape.py
и (если есть аргумент --mine) моя test_escape_r4.py. Вывод — results_<имя>.json рядом."""
import json, os, subprocess, sys, shutil, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, HERE); from mutants_r4 import M
TMP = os.path.join(HERE, "..", "_tmp", "mut"); os.makedirs(TMP, exist_ok=True)
SRC = open(os.path.join(ROOT, "fmm/escape.py"), encoding="utf-8").read()
TESTS = {"author": [os.path.join("FMMDIR", "test_escape.py")], "mine": [os.path.join(HERE, "..", "test_escape_r4.py")],
         "both": [os.path.join("FMMDIR", "test_escape.py"), os.path.join(HERE, "..", "test_escape_r4.py")]}
def one(arg):
    (mid, old, new), which = arg
    d = os.path.join(TMP, mid + "_" + which); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for f in os.listdir(os.path.join(ROOT, "fmm")):
        if f in ("escape.py", "__pycache__"): continue
        os.symlink(os.path.join(ROOT, "fmm", f), os.path.join(d, f))
    src = SRC if old is None else SRC.replace(old, new, 1)
    if old is not None: assert SRC.count(old) == 1 and src != SRC, mid
    open(os.path.join(d, "escape.py"), "w", encoding="utf-8").write(src)
    t = os.path.join(d, "_t"); os.makedirs(t); res = {"id": mid, "killed_by": None, "info": ""}
    for tf in TESTS[which]:
        tf = tf.replace("FMMDIR", d)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TMPDIR=t, ESCAPE_DIR=d)
        try:
            p = subprocess.run([sys.executable, tf], cwd=t, env=env, capture_output=True, text=True, timeout=110)
            out = p.stdout + p.stderr; ok = "ИТОГ: всё прошло" in p.stdout and p.returncode == 0
        except subprocess.TimeoutExpired:
            out, ok = "TIMEOUT", False
        if not ok:
            fl = [l for l in out.splitlines() if l.startswith("ОТКАЗ")]
            res["killed_by"] = os.path.basename(tf); res["info"] = (" | ".join(fl[:3]) if fl else (out.strip().splitlines() or ["пусто"])[-1])[:300]
            break
    shutil.rmtree(d, ignore_errors=True); return res
if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "author"; want = sys.argv[2:]; nw = int(os.environ.get("NW", "2"))
    todo = [(("ORIG", None, None), which)] + [(m, which) for m in M if not want or m[0] in want]
    out = {}
    with ThreadPoolExecutor(nw) as ex:
        for r in ex.map(one, todo):
            out[r["id"]] = r; print(r["id"], r["killed_by"] or "ЖИВ", r["info"][:140], flush=True)
            json.dump(out, open(os.path.join(HERE, f"results_{which}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
