import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
e=R("texts2","texts")["пакет → вид → байт"]; own={c:[k for k in R(f"one_{c}","pieces") if k.strip()] for c in ORDER}
s={k:v.get("Rust",0)+v.get("C и ассемблер",0) for k,v in e.items()}; al={k:sum(v.values()) for k,v in e.items()}
def calc(sz,lang=True):
    heavy={}
    for k,v in sz.items(): n=k.rsplit(" ",1)[0]; heavy[n]=max(heavy.get(n,0),v)
    a=0; other=0
    for c in ORDER:
        if lang: a+=sz["сам язык"]
        for k in own[c]:
            if k in sz: a+=sz[k]
            else: a+=heavy.get(k.rsplit(" ",1)[0],0); other+=1
    one=sum(sz.values())-(0 if lang else sz["сам язык"]); return a,one,one/a,other
print("Rust+C",calc(s)); print("без языка",calc(s,False)); print("всё, с данными",calc(al)); 
per={c:(s["сам язык"]+sum(s.get(k,0) for k in own[c]))/1e6 for c in ORDER}; print({c:round(v) for c,v in per.items()})
print("aws-lc",e.get("aws-lc-sys 0.47.0"),[c for c in ORDER if any(k.startswith("aws-lc-sys") for k in own[c])])
# только в общей (никто не собирал) 
allown={k for c in ORDER for k in own[c]}; print("в базе, но ни у кого",len([k for k in e if k not in allown and k!="сам язык"]), sum(s[k] for k in e if k not in allown and k!="сам язык")/1e6)
