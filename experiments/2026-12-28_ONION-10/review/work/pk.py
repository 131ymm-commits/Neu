import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
c=R("single","copies"); by=c["точный кусок"]["по пакетам → [байт, из них нужно одной программе]"]; inn=c["внутри химеры"]["по пакетам → [байт, у кого]"]
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
one={k:v for k,v in inn.items() if isinstance(v[1],list) and len(v[1])==1}
print("packages with one owner",len(one),sum(v[0] for v in one.values())/1e6)
base=lambda k:k.split("[")[0]
own=[k for k in one if any(base(k).startswith(n.replace("-","_")+"_") or base(k)==n.replace("-","_") for n in ORDER)]
print("own-named",len(own),sum(one[k][0] for k in own)/1e6)
oth={k:v for k,v in one.items() if k not in own}
print("other single-owner",len(oth),sum(v[0] for v in oth.values())/1e6)
for k,v in sorted(oth.items(),key=lambda x:-x[1][0])[:45]: print("  ",k,round(v[0]/1e6,2),v[1])
