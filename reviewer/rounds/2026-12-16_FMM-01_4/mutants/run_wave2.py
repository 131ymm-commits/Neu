"""Вторая волна: каждый мутант — самопроверка автора и мой патч, порознь. Вывод results_wave2.json."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants as RM
from mutants_r4_wave2 import M2
def one(m):
    a = RM.one((m, "author")); b = RM.one(((m[0] + "_m",) + tuple(m[1:]), "mine"))
    return {"id": m[0], "author": a["killed_by"], "mine": b["killed_by"], "info_mine": b["info"][:200], "info_author": a["info"][:200]}
if __name__ == "__main__":
    out = {}
    with ThreadPoolExecutor(int(os.environ.get("NW", "3"))) as ex:
        for r in ex.map(one, [("ORIG", None, None)] + M2):
            out[r["id"]] = r; print(r["id"], "автор:", r["author"] or "ЖИВ", "| мой:", r["mine"] or "ЖИВ", "|", r["info_mine"][:100], flush=True)
    json.dump(out, open(os.path.join(HERE, "results_wave2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
