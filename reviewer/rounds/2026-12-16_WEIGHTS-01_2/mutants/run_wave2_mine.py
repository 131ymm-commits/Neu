"""Мой патч против выбранных мутантов второй волны: python3 run_wave2_mine.py V07 V09 … → results_wave2_mine.json."""
import json, os, sys, shutil
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM, run_wave2 as R2
from mutants_r2_wave2 import M2
def one(m):
    mid, old, new = m; d, t = RM.prep("w2m_" + mid, old, new); ok, out = R2.run1([sys.executable, R2.MINE], d, t); shutil.rmtree(d, ignore_errors=True)
    fl = [l for l in out.splitlines() if l.startswith("СБОЙ")]; return {"id": mid, "mine": not ok, "info": (" | ".join(fl[:2]) if fl else out.strip().splitlines()[-1])[:240]}
if __name__ == "__main__":
    out = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(one, [("ORIG", None, None)] + [m for m in M2 if m[0] in sys.argv[1:]]):
            out[r["id"]] = r; print(r["id"], "убит" if r["mine"] else "ЖИВ", r["info"][:160], flush=True)
    json.dump(out, open(os.path.join(HERE, "results_wave2_mine.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
