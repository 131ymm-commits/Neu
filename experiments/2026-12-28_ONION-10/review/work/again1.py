import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
for c in "photocraft vectorcraft soundcraft designcraft deckcraft texturecraft effectcraft".split():
    a=R(f"again1_{c}","again"); print("=====",c,"раз",a["раз"],{k:v for k,v in a.items() if k not in("вопросы","программа","раз")} if c!="effectcraft" else {k:(v if not isinstance(v,(list,dict)) or len(str(v))<1500 else str(v)[:1500]) for k,v in a.items() if k!="вопросы"})
    for q,t in a["вопросы"].items():
        s={k:[(n,x) for n,x in v] for k,v in t.items()}
        rx=[x for n,x in s["Р"]]; hx=[x for n,x in s["обычная"]]; ox=[x for n,x in s["О"]]
        print("  Q",q[:90],"| разных ответов Р/О/Х",len(rx),len(ox),len(hx),"| Х==О",sorted(hx)==sorted(ox),"| Х∩Р",bool(set(hx)&set(rx)))
