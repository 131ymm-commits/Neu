"""6260 отказов: команда только для окна / сейчас недоступна / не хватает параметра (по словам самой программы)."""
import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
n=win=now=par=both=rest=0
for c in ORDER:
    for q,t in R(f"ask_{c}","said").items():
        if "{" not in q or not (re.search(r'"isError": true',t) or re.search(r'"code": -\d+',t)): continue
        x="desktop UI command" in t; y=bool(re.search(r"not available right now|is not available|not available:",t)); z=bool(re.search(r"missing|required|must be|invalid param|bad param|did not match any variant",t))
        n+=1; win+=x; now+=y; par+=z; both+=(x or y) and z; rest+=not(x or y or z)
print("отказов",n,"| только для окна",win,"| сейчас недоступна",now,"| не хватает параметра",par,"| и то и другое",both,"| иное",rest)
