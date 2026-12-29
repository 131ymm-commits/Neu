"""Чем программы «отдельно» отличаются от выпущенных издателем: заплаты ONION-09, поднятые версии, подмены."""
import json
from collections import Counter
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
P=Path("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-09/run")
O="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
size=lambda v: len(v) if isinstance(v,(list,dict)) else (v or 0); s=Counter(); where=Counter()
for n in O:
    d=R(f"one_{n}","one")["дерево"]; t=d.get(n) or next(iter(d.values())); s["подмен добавлено"]+=size(t.get("подмен добавлено")); s["версий поднято"]+=size(t.get("поднято версий")); s["программ с поднятыми версиями"]+=size(t.get("поднято версий"))>0; fix=t.get("правка"); s["программ с заплатой"]+=bool(fix)
    if not fix: continue
    f="";
    for l in (P/fix).read_text(errors="replace").splitlines():
        if l.startswith("+++ "): f="окна" if "ui-egui" in l or "/apps/" in l else "прочее"; continue
        if l.startswith("--- "): continue
        if l[:1] in "+-" and l[:1]: s["строк "+l[0]]+=1; where[f]+=1
print(dict(s)); print("где правлено, строк:",dict(where))
