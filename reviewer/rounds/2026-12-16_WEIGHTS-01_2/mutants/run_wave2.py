"""Вторая волна: каждый мутант — мой патч и самопроверки автора (все, без остановки на первом сбое моего). Вывод results_wave2.json."""
import json, os, subprocess, sys, time, shutil
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM
from mutants_r2_wave2 import M2
MINE = os.path.join(HERE, "..", "test_wdiary_r2_reviewer.py")
def run1(cmd, d, t):
    try:
        p = subprocess.run(cmd, cwd=RM.ROOT, env=dict(RM.ENV, TMPDIR=t, WDIARY_DIR=d), capture_output=True, text=True, timeout=150)
        out = p.stdout + p.stderr; return "ИТОГ: всё прошло" in p.stdout, out
    except subprocess.TimeoutExpired: return False, "TIMEOUT"
def one(m):
    mid, old, new = m; d, t = RM.prep("w2_" + mid, old, new); r = {"id": mid, "mine": None, "author": None, "info_mine": ""}
    ok, out = run1([sys.executable, MINE], d, t); r["mine"] = not ok
    fl = [l for l in out.splitlines() if l.startswith("СБОЙ")]; r["info_mine"] = (" | ".join(fl[:2]) if fl else (out.strip().splitlines() or ["пусто"])[-1])[:240]
    for tf in RM.TESTS:
        ok, out = run1([sys.executable, os.path.join(d, tf)], d, t)
        if not ok: r["author"] = tf; break
    shutil.rmtree(d, ignore_errors=True); return r
if __name__ == "__main__":
    todo = [("ORIG", None, None)] + M2; out = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(one, todo):
            out[r["id"]] = r; print(r["id"], "мой:", "убит" if r["mine"] else "ЖИВ", "| автор:", r["author"] or "ЖИВ", "|", r["info_mine"][:110], flush=True)
    json.dump(out, open(os.path.join(HERE, "results_wave2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
