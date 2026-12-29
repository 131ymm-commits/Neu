import json,re
from pathlib import Path
from collections import defaultdict
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
c=R("single","copies"); inn=c["внутри химеры"]["по пакетам → [байт, у кого]"]
base=lambda k:k.split("[")[0]
g=defaultdict(list)
for k,v in inn.items(): g[base(k)].append((k,v[0],v[1]))
dup={b:v for b,v in g.items() if len(v)>1}
print("packages names with >1 hash",len(dup))
single=[(b,k,n,w) for b,v in dup.items() for k,n,w in v if isinstance(w,list) and len(w)==1]
print("single-owner bytes in names with >1 hash",sum(x[2] for x in single)/1e6)
per=defaultdict(int)
for b,k,n,w in single: per[w[0]]+=n
print(dict(per))
S=[(k,round(n/1e6,2)) for b,k,n,w in single if w==["stencilcraft"]]; print(len(S),sum(n for _,n in S)); print(sorted(S,key=lambda x:-x[1])[:40])
for b,v in sorted(dup.items(),key=lambda x:-sum(i[1] for i in x[1]))[:40]: print(b,[(k.split("[")[1][:4],round(n/1e6,2),w if isinstance(w,list) else w) for k,n,w in v])
