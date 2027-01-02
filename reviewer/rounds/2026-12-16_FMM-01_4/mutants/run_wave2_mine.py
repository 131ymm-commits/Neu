"""Мой патч против выбранных мутантов второй волны FMM: python3 run_wave2_mine.py F12 F16 …"""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM
from mutants_r4_wave2 import M2
if __name__ == "__main__":
    todo = [(("ORIG", None, None), "mine")] + [((m[0] + "_m2",) + tuple(m[1:]), "mine") for m in M2 if m[0] in sys.argv[1:]]
    out = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(RM.one, todo):
            out[r["id"]] = r; print(r["id"], r["killed_by"] or "ЖИВ", r["info"][:150], flush=True)
    json.dump(out, open(os.path.join(HERE, "results_wave2_mine.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
