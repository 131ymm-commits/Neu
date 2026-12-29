import json,sys
from pathlib import Path
def shape(x,d=0,mx=4):
    p="  "*d
    if isinstance(x,dict):
        ks=list(x)
        if d>=mx: print(p+f"dict[{len(ks)}] {ks[:4]}"); return
        for k in ks[:14]:
            v=x[k]
            if isinstance(v,(dict,list)): print(p+str(k)[:90]+f": {type(v).__name__}[{len(v)}]"); shape(v,d+1,mx)
            else: print(p+str(k)[:90]+": "+repr(v)[:120])
        if len(ks)>14: print(p+f"... +{len(ks)-14}")
    elif isinstance(x,list):
        if x and all(not isinstance(v,(dict,list)) for v in x): print(p+repr(x)[:200]); return
        for v in x[:2]: shape(v,d+1,mx)
        if len(x)>2: print(p+f"... +{len(x)-2}")
    else: print(p+repr(x)[:120])
B=Path("/home/user/Neu/gha_out")
for a in sys.argv[2:]:
    print("=====",a); shape(json.loads((B/a).read_text()),0,int(sys.argv[1]))
