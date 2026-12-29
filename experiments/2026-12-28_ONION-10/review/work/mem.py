import json,statistics
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
for j in ("chimera","chimera_b"):
    d=R(j,"measure"); M=d["память"]; print("==",j)
    med={}
    for k,ts in M.items():
        v=[t["всего, КБ"] for t in ts]; med[k]=sorted(v)[1]; print(k,[round(x/1024) for x in v],"mid",round(med[k]/1024,1), "spread%",round(100*(max(v)-min(v))/med[k],1),"quiet",[t["не ответили"] for t in ts])
    for kind in ("обычная","закреплённая"):
        a,b=[ [t["всего, КБ"] for t in M[f"{kind}, {w}"]] for w in ("раздельно","химера")]
        print(kind,"ratio mid",round(sorted(b)[1]/sorted(a)[1],3),"по парам",[round(y/x,3) for x,y in zip(a,b)],"мин/макс", round(min(b)/max(a),3), round(max(b)/min(a),3),"ratio mean",round(sum(b)/sum(a),3))
    # виды
    for k,ts in M.items():
        t=sorted(ts,key=lambda t:t["всего, КБ"])[1]; print(k,{x:round(v/1024,1) for x,v in t["виды"].items() if "Pss" in x or "Private_Dirty" in x})
    parts=d["части файла"]; own=lambda t:t.get(".data.rel.ro",0)+t.get(".got",0); fx=lambda t:t.get(".rela.dyn",0); apart=[t for k,t in parts.items() if k!="chimera"]; w=parts["chimera"]
    print("tables MB",own(w)/1e6,own(w)/2**20,"exp chimera MiB",(own(w)*18+fx(w))/2**20,"exp chimera if .rela.dyn private",(own(w)+fx(w))*18/2**20,"removed",(med["обычная, химера"]-med["закреплённая, химера"])/1024,"apart exp",sum(own(t)+fx(t) for t in apart)/2**20,"apart removed",(med["обычная, раздельно"]-med["закреплённая, раздельно"])/1024)
