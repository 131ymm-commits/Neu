import json,re
from collections import defaultdict,Counter
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
own={c:{k:v for k,v in R(f"one_{c}","pieces").items() if k.strip()} for c in ORDER}; com={k:v for k,v in R("chimera","pieces").items() if k.strip()}
def line(k):
    n,v=k.rsplit(" ",1); m=re.match(r"(\d+)\.(\d+)\.(\d+)",v)
    if not m: return (n,v)
    a,b,c=map(int,m.groups()); return (n,(a,) if a else (0,b) if b else (0,0,c))
have=defaultdict(dict)
for k,s in com.items(): have[line(k)][k]=set(s)
known={k for t in own.values() for k in t}
pairs=ver=nobody=extra=both=miss=0; extra_same=0; pv=Counter(); byprog=defaultdict(Counter); down=0
for c,t in own.items():
    for k,s in t.items():
        now=have.get(line(k))
        if not now: miss+=1; continue
        pairs+=1; ch=k not in now; ver+=ch; byprog[c]["pairs"]+=1; byprog[c]["ver"]+=ch
        if ch and not (known & set(now)): nobody+=1; pv[k+" → "+",".join(now)]+=1; byprog[c]["nobody"]+=1
        f=now[k] if not ch else set().union(*now.values()); e=not f<=set(s); extra+=e; both+=e and ch; extra_same+=e and not ch; byprog[c]["extra"]+=e
print("pairs",pairs,"ver",ver,"nobody",nobody,"extra",extra,"both",both,"extra with same version",extra_same,"no line",miss)
kinds={(k,*sorted(s)) for t in own.values() for k,s in t.items()}; print("kinds",len(kinds),"common",len(com),"common w/o connectors",len([k for k in com if not k.startswith(("one-","chimera "))]),"distinct name-version in own",len(known), "own total pairs",sum(len(t) for t in own.values()))
print(len(pv)); print(pv.most_common(60))
print({c:dict(v) for c,v in byprog.items()})
for n in ("wgpu-hal","egui-wgpu","egui-phosphor"): print(n,{c:[k for k in t if k.rsplit(" ",1)[0]==n] for c,t in own.items() if any(k.rsplit(" ",1)[0]==n for k in t)},[k for k in com if k.rsplit(" ",1)[0]==n])
print("--- прирост против просьб соседей")
import statistics
S={c:(R(f"one_{c}","one")["размер"]["без неё"],R("chimera","many")["размер"]["обычная"][c+"-cli"]["без неё"]) for c in ORDER}
g=[(S[c][1]-S[c][0])/1e6 for c in ORDER]; e=[byprog[c]["extra"] for c in ORDER]; v=[byprog[c]["ver"] for c in ORDER]
def r(a,b):
    ma,mb=statistics.mean(a),statistics.mean(b); return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))**.5
print([round(x,1) for x in g]); print("corr growth/extra",round(r(g,e),2),"growth/ver",round(r(g,v),2))
