"""Почему программы отказывали: тексты отказов по видам."""
import json,re,sys
from collections import Counter
from pathlib import Path
RUN="/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run"
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
tot=Counter(); byc={}
for c in ORDER:
    s=R(f"ask_{c}","said"); k=Counter()
    for q,a in s.items():
        if "{" not in q: continue
        if not (re.search(r'"isError": true',a) or re.search(r'"code": -\d+',a)): continue
        m=re.search(r'"(?:text|message)": "((?:[^"\\]|\\.)*)"',a); t=(m[1] if m else a)[:160]
        t=re.sub(r"[`'\"\\]+[^`'\"\\]{1,60}[`'\"\\]+","‹›",t); t=re.sub(r"\d+","#",t); t=re.sub(r"[a-z][\w]*(?:\.[\w]+)+","‹id›",t)
        k[t[:90]]+=1
    byc[c]=k; tot.update(k)
    print(c,sum(k.values()),k.most_common(3))
print("ВСЕГО",sum(tot.values()),"видов",len(tot))
for t,n in tot.most_common(40): print(n,t)
