"""Просьба spot.findFilmDefects у lightcraft: в каком списке она стоит в каждом прогоне судьи. python3 -I -B light.py"""
import json, sys
from pathlib import Path
G = Path("/home/user/Neu/gha_out")
def walk(x, path=()):
    if isinstance(x, dict):
        for k, v in x.items():
            if "spot.findFilmDefects" in str(k): yield path + (str(k)[:90],), (v if not isinstance(v, (dict, list)) else type(v).__name__ + str(len(v)))
            yield from walk(v, path + (str(k)[:60],))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            if isinstance(v, str) and "spot.findFilmDefects" in v: yield path + (i,), v[:160]
            else: yield from walk(v, path + (i,))
for d in sorted(G.glob("onion10_*lightcraft*")):
    print("==", d.name, sorted(p.name for p in d.iterdir()))
    for f in sorted(d.glob("judge*.json")):
        j = json.loads(f.read_text())
        q = j.get("вопросы", {})
        print("  ", f.name, {k: (v if not isinstance(v, (list, dict)) else len(v)) for k, v in q.items()} if isinstance(q, dict) else type(q))
        for p, v in walk(j): print("      ", " → ".join(map(str, p)), "|", v)
