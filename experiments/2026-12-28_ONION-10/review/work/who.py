import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
own={c:{k:v for k,v in R(f"one_{c}","pieces").items() if k.strip()} for c in ORDER}; com={k:v for k,v in R("chimera","pieces").items() if k.strip()}
def show(name):
    print("==",name,"| общая:",{k:v for k,v in com.items() if k.rsplit(" ",1)[0]==name})
    for c in ORDER:
        t={k:v for k,v in own[c].items() if k.rsplit(" ",1)[0]==name}
        if t: print("   ",c,t)
for n in ("ruzstd","craft-audio","pic-scale","flate2","miniz_oxide","zlib-rs"): show(n)
print(len(com),[k for k in com if k.startswith(("one-","chimera"))][:3],len([k for k in com if k.startswith(("one-","chimera "))]))
