"""Мой патч test_school_r4.py против живых мутантов (живых на девяти самопроверках задания дня, results_author.jsonl).
python3 run_mine4.py [--procs 3] [--out results_mine.jsonl] [id ...]   (без id — все живые из results_author.jsonl)"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import run_mutants4 as RM
from mutants4 import M
alive = [json.loads(l)["id"] for l in open(os.path.join(HERE, "results_author.jsonl")) if json.loads(l)["author"] == "alive"]
ids = [a for a in sys.argv[1:] if re.fullmatch(r"[A-Z]+\d+[a-z]?", a)] or alive
procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 3
out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(HERE, "results_mine.jsonl")


def one(m):
    d = RM.make(m[0], m); r = RM.run_test(d, "mine", failfast=True)
    import shutil; shutil.rmtree(d, ignore_errors=True)
    return {"id": m[0], "file": m[1], "note": m[3], "mine": r}


with ThreadPoolExecutor(procs) as ex:
    for r in ex.map(one, [m for m in M if m[0] in ids]):
        open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False), flush=True)
